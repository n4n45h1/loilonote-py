# ノート・カード編集

通常の個人ノートを編集できます。編集者の情報はクライアントを作る際に一度だけ指定します。

```python
from loilonote import Editor, LoiLoNote

editor = Editor(
    user_id=your_user_id,
    display_name=your_display_name,
    device_id=your_device_id,
)

with LoiLoNote.from_cookies(editor=editor) as client:
    note = client.notes.get(note_id, course_id="self-study")
    card = note.cards.add_text("今日の復習")
    note.cards.edit(card.id, background_color="#FFB3DDFC")
    print(note.text)
    note.save()
```

ID、表示名、デバイス ID は認証済みの本人の値を指定してください。授業内のノートは実際の course_id または course.notes を使います。

## カード操作

| 操作 | メソッド |
| --- | --- |
| 一覧・取得 | note.cards.list(), note.cards.get(card_id) |
| テキスト | note.cards.add_text() |
| 本文・色・位置 | note.cards.edit() |
| 連結・解除 | note.cards.connect(), note.cards.disconnect() |
| 入れ子・複製 | note.cards.nest(), note.cards.duplicate() |
| 削除 | note.cards.delete() |
| 素材・写真・テスト | note.cards.add_asset(), note.cards.add_photo(), note.cards.add_quiz() |
| 録音・手書き | note.cards.add_recording(), note.cards.add_stroke() |
| 素材取得・描画 | note.cards.download_asset(), note.cards.render() |

引数は [API リファレンス](api-reference.md) を参照してください。

`note.cards.edit(card.id, text="新しい本文")` で既存テキストカードの本文を変更できます。Web 版と同じ方式で、変更部分だけを差し替えます。変更していない部分の書式（太字・色・文字サイズ）はそのまま残り、挿入した文字は編集位置の書式を引き継ぎます。

## 保存

テキスト・位置・構造の変更はローカルで保持されます。写真・録音・手書きでは素材を先にサーバーへアップロードする場合があります。ノート本体は note.save() で変更されます。

- note.dirty で未保存の変更を確認できます。
- note.discard() はノートのローカル編集を破棄します。アップロード済みの素材は残る場合があります。
- 保存前にサーバーのリビジョンを確認します。変わっていた場合は NoteConflictError、確認できない場合は ProtocolError になります。
- 事前確認は非原子的です。同時編集を完全に防止するものではなく、自動マージや自動再試行も行いません。

共有ノート・共同編集はこの編集機能の対象外です。[動作確認状況](verification.md) を参照してください。
