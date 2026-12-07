# 高水準 SDK (v0.2.0)

既存の低水準 API と互換性を維持した、型付きのリソース API です。現在は同期クライアントのみです。

## 読み取り

認証は従来どおりです。[認証ガイド](authentication.md) を参照してください。

```python
from loilonote import LoiLoNote

with LoiLoNote.from_cookies() as loilo:
    for course in loilo.courses.list():
        print(course.id, course.name)
        for note in course.notes.iter(max_items=10):
            print(note.name)
```

- `loilo.notes.list()` は自主学習ノート。授業を指定する場合は `loilo.notes.list(course_id)`。
- `iter()` は自動ページングの遅延イテレータ、`list()` は結果をリスト化します。大きな一覧には `max_items` を指定してください。
- `note_ref.open()` または `loilo.notes.get(note_id)` で通常の個人ノートを開きます。
- `document.cards` はカードの ID、種別、既知のテキストを持ちます。`document.text` はテキストの連結です。画像・PDF の OCR、音声文字起こしは行いません。
- `loilo.materials.get(group_id)` は資料箱、`loilo.assignments.iter(course_id)` は提出箱のページングを行います。提出箱の詳細フィールドは生の JSON を維持しています。
- 検索は `loilo.notes.search(text_query)` または `loilo.materials.search(text_query)`。検索には realtime extra が必要です。ノート検索は授業単位ではなく全体検索です。

## 個人ノート編集

編集者の ID、名前、デバイス ID は認証済みの本人の値を明示してください。ノートの最終更新者を自動的に本人とみなすことはしません。

```python
from loilonote import EditorIdentity, LoiLoNote

editor = EditorIdentity(
    user_id=your_user_id,
    display_name=your_display_name,
    device_id=your_device_id,
)
with LoiLoNote.from_cookies() as loilo:
    note = loilo.notes.get(
        note_id, course_id="self-study", editor=editor
    )
    card = note.add_text("今日の復習")
    note.edit_card(card.id, background_color="#FFB3DDFC")
    print(note.text)
    # 以下を呼ぶまでサーバー上のノートは変更されない。
    note.save()
```

授業内の個人ノートは実際の course_id を指定してください。複数のローカル変更を1回のリビジョンとして保存し、保存前に HEAD で元のリビジョンと比較します。変更済みの場合は NoteConflictError、リビジョンを確認できない場合は ProtocolError になります。これは非原子的な事前確認で、同時編集の競合を完全には防げません。別のエディタを閉じてから利用し、失敗後に自動再試行しないでください。

`discard()` は未保存のローカル編集を破棄します。`render()` / `pdf()` は既定でオフライン描画です。必要な素材を取得する場合のみ `fetch_assets=True` を明示してください。PNG/PDF の書き出しとカード連結・入れ子・複製・削除にも対応します。

共有ノート、録音・写真の新規アップロード、リアルタイム共同編集は高水準編集の対象外です。これらの既存低水準 API は変更していません。新しい高水準層はモックテスト対象であり、実アカウントの保存動作は別途検証が必要です。

## 低水準 API

従来の `loilo.list_courses()`、`loilo.download_note(...)`、`loilo.upload_note(...)` などはそのまま利用できます。[全 API リファレンス](api-reference.md)。
