# ノート・カード編集

通常の個人ノートは NoteDocument と Cards を使って編集します。操作はローカルに蓄積され、save() を呼ぶまでノート本体は変更されません。

## Python からの編集

```python
from loilonote import EditorIdentity, LoiLoNote

editor = EditorIdentity(
    user_id=your_user_id,
    display_name=your_display_name,
    device_id=your_device_id,
)
with LoiLoNote.from_cookies() as client:
    note = client.notes.get(note_id, course_id="self-study", editor=editor)
    card = note.cards.add_text("今日の復習")
    note.cards.edit(card.id, background_color="#FFB3DDFC")
    print(note.text)
    note.save()
```

ID、表示名、デバイス ID は認証済みの本人の値を指定してください。授業内の個人ノートでは実際の course_id を指定します。ノートの最終更新者を本人と仮定することはありません。

## カード操作と書き出し

| 操作 | メソッド |
| --- | --- |
| 取得 | note.cards.list(), note.cards.get(card_id) |
| 追加・編集 | note.cards.add_text(), note.cards.edit() |
| 連結・解除 | note.cards.connect(), note.cards.disconnect() |
| 入れ子・複製 | note.cards.nest(), note.cards.duplicate() |
| 削除 | note.cards.delete() |
| 画像・PDF | note.cards.render(), note.render(), note.pdf() |
| 破棄・保存 | note.discard(), note.save() |

引数は [API リファレンス](api-reference.md) を参照してください。旧形式の note.add_text() なども残していますが、カード操作は note.cards を推奨します。

## 保存リクエストと共同編集

複数のローカル変更を1回のリビジョンとして保存します。保存前に HEAD で元のリビジョンと比較し、変更済みなら NoteConflictError、確認できなければ ProtocolError となります。これは非原子的な事前確認で、同時編集は完全には防げません。他のエディタを閉じ、失敗後に自動再試行しないでください。

共有ノート・共同編集は対象外です。新しいインターフェースの書き込みはモックテストでの検証で、実アカウントでの動作は別途確認が必要です。

## 手書き

手書き、写真・録音のアップロードなどは従来のヘルパを利用します。これらはノート保存前にも素材をアップロードする場合があります。[アーカイブ編集](note-archive.md#手書き)。

### 写真・録音・テスト

[アーカイブ編集・検証記録](note-archive.md#写真録音テスト) を参照してください。カード形式や座標については [ファイル形式](file-formats.md)。
