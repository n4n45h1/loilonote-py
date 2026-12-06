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
- 画像カードは `type: "picture"` で `content.asset.remote_id` に画像アセットを参照します。画像回転用に `content.rotated_image_archive` があります。シンキングツールは下表を参照してください。個別の図形の形式は未確認です。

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

## カード操作と書き出し

Web 7.13.0 の公開バンドル、Chrome DevTools Protocol で観測した HTTP ステータス、および自主学習ノートの保存前後の ZIP を比較しました。共同編集の送受信はこの検証の対象外です。

| 操作 | 形式・API | Python と実測結果 |
| --- | --- | --- |
| 連結・解除 | `data.connections` に `{"from":"…","to":"…","as_different_group":false}`。Web 内部は `connectorConnected` / `connectorDisconnected` | `connect_cards` / `disconnect_cards`。Chrome で連結、Python で連結・解除後の再取得を確認 |
| コピー・複製 | Web の `cardsCopied` がカード、子ツリー、接続などを扱う | `duplicate_card` はサブツリーと内部接続を新 ID で複製し、素材は再利用。Chrome の複製と Python の再取得を確認。クリップボードへのコピーは未検証 |
| 削除 | Web 内部は `cardDeleted`。カードと子孫を除く | `delete_card` の保存・再取得で確認。Chrome では確認ダイアログまで到達したが、削除はアーカイブに反映されなかった |
| 別カードに入れる・取り出す | `data.tree_states` の `children`。Web 内部は `treeStateChanged` | `nest_card`。Python で移動・取り出しを保存・再取得。Chrome の操作による入れ子の保存は未確認 |
| ノート ZIP | `POST /api/notes/{id}/export` に参照素材 ID の配列 | `export_note_archive` で ZIP を取得。通常の `download_note` はノート本体 |
| カード PDF／画像／動画 | PDF・PNG はブラウザ内の描画処理から Blob を生成して保存。素材の取得とカード全体の出力は別処理 | Chrome で PDF と PNG のダウンロードを確認。Python では `render_card` と `render_note_pdf` でラスター出力。動画出力は未対応 |
| 素材のダウンロード | `GET /api/assets/{id}`。元の素材であり、手書き等を合成しない | `download_card_asset` で PNG、Thinking Tool PDF、WAV の参照を解決し、元カードと同じバイト列を確認 |
| ファイル・音楽 | `POST /api/generic_files` → `POST /api/assets`。素材は `content.asset.remote_id`、音声の再生範囲は `in_point` / `out_point` | Chrome で PNG・WAV を追加。`add_asset_card` は既存アセットから画像・PDF・音声カードを作成。BGM の設定と再生は未確認 |
| シンキングツール | `type: "pdf"`、`content.usage: "thinking_tool"`、`page_size` / `page_index` を持つ | `add_asset_card(kind="thinking_tool")`。Chrome と Python で同じ 2 Circle Venn の表示を確認 |
| テキスト | `type: "title"` と `gadgets.title` | `add_text_card`。検証は上記参照 |
| カメラ | 写真は JPEG を素材としてアップロードし、`type: "picture"` の `content.asset` から参照 | Chrome の仮想カメラで撮影・保存・再取得。`add_photo_card` で作った JPEG カードも Chrome で確認 |
| 録音 | Web の録音参照は `gadgets.naration`。素材のメタデータに `duration` | Chrome の仮想マイクでは録音操作まで実行したが、UI 録音の保存は確認できず。`add_card_recording` は WAV の書き込み・再取得と Chrome の 1 秒の再生欄を確認 |
| 地図 | 公開モデルに `type: "map"` と `content.asset` が存在 | 個人ノートの作成メニューと Web 追加ダイアログに地図の入口は見つからず。作成・保存の形式は未確認、ヘルパなし |
| テスト・アンケート | 補助サービスのクイズ作成（`POST /api/quiz`）→ cover 取得 → `type: "quiz"` の `content.quiz_id` を参照 | Chrome でテストの作成と保存を確認。`add_quiz_card(preset="test")` で同じ本人所有テストを参照したカードを作り、再取得と表示を確認。アンケートは未検証 |
| 印刷 | Web 7.13.0 のカード編集ではカード印刷用 API／操作を特定できず | カード PDF を出力してブラウザや PDF ビューアーで印刷する経路。実際のプリンター出力は未検証 |

```python
from loilonote import connect_cards, download_card_asset, export_note_archive

data, version, assets = connect_cards(
    loilo.download_note(note_id),
    first_id,
    second_id,
    updater_id=user_id,
    device_id=device_id,
)
loilo.upload_note(id=note_id, version=version, data=data, assets=assets)

original_bytes = download_card_asset(loilo, loilo.download_note(note_id), picture_id)
note_zip = export_note_archive(loilo, note_id)
```

構造を編集するヘルパは通常の個人ノート用です。連結先を上書きせず、既存の連結がサブツリーの外に伸びている場合は先に解除が必要です。折りたたみや特殊な連結グループには制限があります。複製はピン・お気に入りや外部のクイズ／出席レコードを複製しません。カード削除はノート内の参照を除くだけで、サーバー上の素材そのものは削除しません。`add_asset_card` はアセットをアップロードしないため、先に `upload_generic_file` と `create_asset` で用意するか、自分が利用できる既存アセットを指定してください。

### 写真・録音・テスト

```python
from loilonote import add_card_recording, add_photo_card, add_quiz_card

author = {"author_id": user_id, "author_name": display_name, "device_id": device_id}
data, version, assets = add_photo_card(
    loilo, loilo.download_note(note_id), jpeg_bytes, position=(0, 200), **author
)
loilo.upload_note(id=note_id, version=version, data=data, assets=assets)

data, version, assets = add_card_recording(
    loilo,
    loilo.download_note(note_id),
    card_id,
    wav_bytes,
    updater_id=user_id,
    device_id=device_id,
)
loilo.upload_note(id=note_id, version=version, data=data, assets=assets)

data, version, assets = add_quiz_card(
    loilo,
    loilo.download_note(note_id),
    own_quiz_id,
    preset="test",
    position=(200, 200),
    **author,
)
loilo.upload_note(id=note_id, version=version, data=data, assets=assets)
```

- `add_photo_card` は JPEG／PNG の元データと 2 種類のサムネイルをアップロードします。カメラの起動自体は行いません。
- `add_card_recording` はテキスト・写真・PDF カードに音声を添付します。PCM WAV はファイルから秒数を読み取り、WebM 音声は `format="webm", duration=秒数` を指定します（WebM の再生は未検証）。既存の録音には `replace=True` が必要です。
- `add_quiz_card` は本人が所有する既存のクイズの cover を読み取るだけで、クイズ自体は作成・配信・回答しません。クイズを新設する低水準メソッドは `create_quiz(preset="test")` です。クイズの実体は別サービスにあり、カードを削除してもクイズ実体の削除にはなりません。
- カード PDF は公開バンドルの `exportCardAsPdf` → PDF レンダラー → Blob、PNG は `exportCardAsImage` → Canvas → Blob を通り、どちらも `URL.createObjectURL` とダウンロードリンクで保存されます。既存素材はサーバーから取得する場合がありますが、生成結果を返すカードレンダリング API はこの経路にありません。

Python レンダラーは、Web 版のテキスト描画と同じ 480×360 相当の基準面積で文字サイズを換算し、手書き座標は `gadgets.drawn.canvas` から出力画像に変換します。PDF カードのサムネイルには Web 版と同じ `content.page_index` を使います。Pillow とシステムフォントによる近似であり、Web 版の文字組み、字形、線のアンチエイリアスや UI の部品は再現しません。

## 読み取り API の再検証

- 公開 Web バンドルの `getCoursesAttributes` は `GET /api/courses/attributes?ids=…` を定義していますが、調べた画面ではこのメソッドの通信は発生しませんでした。実サービスでは、アクセス可能な授業 ID の JSON 配列を 1 つの `ids` 値として渡すと 200（`status` に2件、`invalid_ids` は空）、スカラーとカンマ区切りは 400。ラッパーはリスト・タプルを JSON 化し、従来の JSON 文字列もそのまま受け付けます。
- Web のノート一覧が使うサムネイルレベルは `small` と `medium`。素材のページ別メタデータのインデックスは 0 始まりです。ルート変更は不要でした。
- 資料箱の資料とタイムラインの資料は、同じ ID の型でも応答が異なりました。試した資料箱の資料はパスが 200、本体が 400、試したタイムラインの資料は本体とサムネイルが 200、パスが 400。Web バンドルにも同じパスがあるため、これらのエラーをラッパーで変換していません。検証したメソッドと未確認条件は [README](README.md#実アカウント検証) を参照してください。
