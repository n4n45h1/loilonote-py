# ファイル形式

Web クライアント 7.13.0 と実際に取得したアーカイブに基づく非公開仕様の調査記録です。別バージョン・共有ノートへの適用は保証しません。

## アーカイブと座標

- `.lnnote` は ZIP。`version` は保存リビジョン、`header` は更新者など、`body` は `format: "note"`、`version: "3.15.0.0"`、`data` を持ちます。カードは `data.frames`、ツリーと接続は `data.tree_states` と `data.connections` にあります。
- `metadata.position.left/top` は名前に反して**カード中心**の机上座標です。Web のモデルは幅・高さの半分を引いて左上を求めます。右・下が正で、ズーム後の画面ピクセルとは異なります。`metadata.layout_size` は机上の幅・高さで、`content.size` は別のカード内キャンバスです。
- 背景色は `content.backcolor`、文字色は `gadgets.title.forecolor`。いずれも `#AARRGGBB`（アルファが先、`FF` は不透明）。背景変更は UI で保存後に `#FFB3DDFC` を確認しました。
- テキストカードは `type: "title"`。本文は `gadgets.title.text`、文字サイズは `font_size` です。30 は保存上のフォントサイズで、表示時はカード寸法やズームで変わり、画面上の 30 CSS px とは限りません。`attributes` にもフォント・サイズと色が入り、`attribute_ranges` は UTF-16 コード単位で範囲を指します。UI で本文を追記した際も保存値が 30 であることを確認しました。同じ type の範囲は重なりません。本文の編集はクライアントの remove/insert と同じ規則で範囲を調整します。削除に完全に含まれる範囲は消え、またぐ範囲は残りの長さに縮み、挿入位置をまたぐ範囲は分割されます。挿入した文字は編集位置の書式（フォント・段落スタイル・文字色・言語）を引き継ぎます。
- `vertical`、`h_alignment`、`v_alignment` で文字方向と配置を指定します。Web 7.13.0 の通常のタイトル編集コマンドには、文字だけの XY 位置や回転角の指定がありません。カードの回転操作も画像カードに限定されています。ヘルパが移動するのは文字だけでなくカード全体です。
- 画像カードは `type: "picture"` で `content.asset.remote_id` に画像アセットを参照します。画像回転用に `content.rotated_image_archive` があります。シンキングツールは[カード操作と書き出し](protocol.md#カード操作と書き出し)を参照してください。個別の図形の形式は未確認です。

## 手書き

UI で鉛筆線を描き、保存後の `gadgets.drawn.asset.remote_id` から `client.assets.download()` で `.lnstroke` を取得できました。UI の例ではキャンバスは 1024 × 768、`type: "pencil"`、色は `#FF131313` でした。

- `.lnstroke` は ZIP で、メンバー `data` に `{"version":"1.3.0.0","format":"drawn","data":{"canvas":…,"contents":[…],"revision":…}}` が入ります。
- 各ストロークは `type`、`id`、`data` を持ちます。座標はカード内の描画キャンバス基準で右・下が正。`data.$binary` は Base64 で、鉛筆などは各点がリトルエンディアン float32 の `x,y`（8バイト）、ストロークの太さは `data.width` です。Web のシリアライザでは `pen`・`brush` の場合、各点が `x,y,width`（12バイト）です。ペン・ブラシや消しゴムは実測していません。
- Web の通常カード向け保存処理は `.lnstroke` 本体と大小の PNG サムネイルを `POST /api/generic_files` にアップロードし、`POST /api/assets` でまとめます。ノート側の `gadgets.drawn` はそのアセットを参照します。資料への注釈には `gadgets.annotations` や資料レイヤー用 API もあり、同じ保存経路とは限りません。

保存時の API と編集方法は [ノート・カード編集](protocol.md#保存リクエストと共同編集) を参照してください。
