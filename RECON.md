# 個人ノートのカード編集

Web クライアント 7.13.0 のモデルと、自主学習の一時ノートで取得したアーカイブを調べた結果です。非公開仕様なので、別バージョンや共有ノートへの適用は保証しません。

## Python からの編集

```python
from loilonote import add_text_card, edit_card

# 新しいテキストカードを追加する場合
data, version, assets = add_text_card(
    latest_archive,
    "メモ",
    author_id=user_id,
    author_name=display_name,
    device_id=device_id,
    position=(160, 80),
    font_size=30,
    text_color="#FF183070",
)

# または、既存カードの背景・位置を更新する場合
data, version, assets = edit_card(
    latest_archive,
    card_id,
    updater_id=user_id,
    device_id=device_id,
    background_color="#FFB3DDFC",
    position=(240, 120),
)
```

どちらもオフラインの加工です。保存する場合だけ `loilo.upload_note(id=note_id, version=version, data=data, assets=assets)` を呼びます（授業内の個人ノートは `course_id` も指定）。本人の ID・表示名・デバイス ID を使い、他のエディタを閉じて最新のアーカイブを取得してから編集してください。ヘルパはノート全体を書き出し、同時編集のマージはしません。

## アーカイブと座標

- `.lnnote` は ZIP。`version` は保存リビジョン、`header` は更新者など、`body` は `format: "note"`、`version: "3.15.0.0"`、`data` を持ちます。カードは `data.frames`、ツリーと接続は `data.tree_states` と `data.connections` にあります。
- `metadata.position.left/top` は名前に反して**カード中心**の机上座標です。Web のモデルは幅・高さの半分を引いて左上を求めます。右・下が正で、ズーム後の画面ピクセルとは異なります。`metadata.layout_size` は机上の幅・高さで、`content.size` は別のカード内キャンバスです。
- 背景色は `content.backcolor`、文字色は `gadgets.title.forecolor`。いずれも `#AARRGGBB`（アルファが先、`FF` は不透明）。背景変更は UI で保存後に `#FFB3DDFC` を確認しました。
- テキストカードは `type: "title"`。本文は `gadgets.title.text`、文字サイズは `font_size` です。30 は保存上のフォントサイズで、表示時はカード寸法やズームで変わり、画面上の 30 CSS px とは限りません。`attributes` にもフォント・サイズと色が入り、`attribute_ranges` は UTF-16 コード単位で範囲を指します。UI で本文を追記した際も保存値が 30 であることを確認しました。
- `vertical`、`h_alignment`、`v_alignment` で文字方向と配置を指定します。Web 7.13.0 の通常のタイトル編集コマンドには、文字だけの XY 位置や回転角の指定がありません。カードの回転操作も画像カードに限定されています。ヘルパが移動するのは文字だけでなくカード全体です。
- 画像カードは `type: "picture"` で `content.asset.remote_id` に画像アセットを参照します。画像回転用に `content.rotated_image_archive` があります。図形・思考ツールの形式は未確認です。

## 手書き

UI で鉛筆線を描き、保存後の `gadgets.drawn.asset.remote_id` から `download_asset` で `.lnstroke` を取得できました。UI の例ではキャンバスは 1024 × 768、`type: "pencil"`、色は `#FF131313` でした。

- `.lnstroke` は ZIP で、メンバー `data` に `{"version":"1.3.0.0","format":"drawn","data":{"canvas":…,"contents":[…],"revision":…}}` が入ります。
- 各ストロークは `type`、`id`、`data` を持ちます。座標はカード内の描画キャンバス基準で右・下が正。`data.$binary` は Base64 で、鉛筆などは各点がリトルエンディアン float32 の `x,y`（8バイト）、ストロークの太さは `data.width` です。Web のシリアライザでは `pen`・`brush` の場合、各点が `x,y,width`（12バイト）です。ペン・ブラシや消しゴムは実測していません。
- Web の通常カード向け保存処理は `.lnstroke` 本体と大小の PNG サムネイルを `POST /api/generic_files` にアップロードし、`POST /api/assets` でまとめます。ノート側の `gadgets.drawn` はそのアセットを参照します。資料への注釈には `gadgets.annotations` や資料レイヤー用 API もあり、同じ保存経路とは限りません。

```python
from loilonote import add_stroke

data, version, assets = add_stroke(
    loilo,
    loilo.download_note(note_id),
    card_id,
    [(80, 100), (150, 160), (240, 80)],
    "#FF2255CC",
    12,
    updater_id=user_id,
    device_id=device_id,
    tool="pencil",
)
loilo.upload_note(id=note_id, version=version, data=data, assets=assets)
```

`add_stroke` は個人ノートのカードに鉛筆・ペン・ブラシを1本追加します。座標と太さは描画キャンバス単位です（標準テキストカードでは 1024 × 768）。ペン・ブラシでは点ごとに `(x, y, width)` で太さを上書きできます。既存の線があれば元のアセットを取得し、ストロークをそのまま残して新しいアセットを作ります。サムネイルは既存プレビューに線を重ねた近似で、Web 版と完全に同一の描画ではありません。

ヘルパはファイルとアセットをアップロードしますが、ノート自体への登録は、返されたデータで `upload_note` を呼んだ場合に確定します。連続して追記する場合は、保存後に最新のノートを取得し直してください。ノート保存をしない場合や途中で通信エラーが発生した場合、作成済みのファイルやアセットが残ることがあります。共同編集の差分・資料注釈は扱いません。

## 保存リクエストと共同編集

個人ノートは `POST /api/notes/upload` の multipart で、`id`、`version`、`data`（ZIP）、`assets`（参照アセット ID の JSON 配列）と、必要なら `course_id` を渡します。

UI 内部には `cardEdited`（`cardId` と `replacement`）、`cardMoved`（`cardId`、`position: {x,y}`、`committed`）、`stroke`（`cardId`、`target`、`operation` など）があります。これらは個人ノートの upload にそのまま渡すリクエストではありません。共同編集には Socket.IO の `joinDocumentRoom` とコマンドメッセージが別にありますが、共同編集ルームでの送受信は未検証です。
