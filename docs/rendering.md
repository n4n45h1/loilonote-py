# 描画・画像・PDF 出力

## クライアントで取得したノートを描画

```python
from pathlib import Path

from loilonote import LoiLoNote

with LoiLoNote.from_cookies() as client:
    note = client.notes.get(note_id)
    note.render().save("desk.png")
    Path("cards.pdf").write_bytes(note.pdf())
```

既定ではダウンロード済みノートの情報を使います。素材の取得が必要な場合は fetch_assets=True を指定してください。特定のカードは note.cards.render(card_id)、PDF のページ指定は note.pdf(card_ids=[card_id]) を利用できます。

## ダウンロード済みノートを描画

```python
from pathlib import Path

from loilonote.rendering import render_card, render_note, render_note_pdf

archive = Path("note.lnnote").read_bytes()
render_card(archive, card_id).save("card.png")
render_note(archive).save("desk.png")
Path("cards.pdf").write_bytes(render_note_pdf(archive))
```

Chrome は不要です。ダウンロード済みの素材は各関数に `assets={asset_id: bytes}` で渡せます。画像と手書きには素材本体、PDF やファイルカードには描画したいページの画像を渡してください。素材をロイロから取得する場合は、認証済みクライアントの Note オブジェクトで `fetch_assets=True` を指定します。描画処理はノートを書き換えません。

背景色・テキストのサイズ、色、配置・手書き（鉛筆、ペン、ブラシ）・写真の EXIF 向き補正に対応します。机上ではカードの配置、入れ子、連結線を描きます。取得できない写真・サムネイル、テスト、地図などは簡易ラベルで代替します。シンキングツールも利用可能なサムネイルがあれば表示します。

日本語フォントは同梱しません。システムの日本語フォントを検出できない場合や書体を選びたい場合は `font_path="/path/to/font.ttc"` を指定してください。文字組みや線の描画は Web 版と完全には一致しません。PDF は既定で最上位カードごとに一枚の画像ページを作ります。`card_ids=[card_id]` でページを選べます。

[ノート・カード編集](note-editing.md) / [ファイル形式](file-formats.md)
