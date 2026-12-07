# 基本操作

[インストール](getting-started.md) と [認証](authentication.md) を済ませてから利用してください。

## 授業とノート

```python
from loilonote import LoiLoNote

with LoiLoNote.from_cookies() as client:
    for course in client.courses.list():
        print(course.id, course.name)
        for note in course.notes.iter(max_items=10):
            print(note.id, note.name)
            print(note.text)
```

一覧からも ID 指定からも同じ `Note` オブジェクトを取得します。一覧取得時にはノート本体はダウンロードしません。text、cards、archive へのアクセス時に必要な内容を取得します。授業に属するノートには course.notes、自主学習ノートには client.notes.list() を使います。

```python
with LoiLoNote.from_cookies() as client:
    course = client.courses.get(course_id)
    note = course.notes.get(note_id)
    for card in note.cards:
        print(card.id, card.kind, card.text)
```

course_id と note_id は対象の ID に置き換えてください。ノートのテキスト抽出は OCR や音声認識を含みません。

## 資料・提出箱

```python
with LoiLoNote.from_cookies() as client:
    course = client.courses.get(course_id)
    for assignment in course.assignments.iter(max_items=10):
        print(assignment.name, assignment.submission_number)

    folder = client.materials.get(group_id)
    for document in folder.documents:
        print(document.id, document.name)
```

資料の本体は client.documents.download(document_id)、素材は client.assets.download(asset_id) で取得します。

## 検索

```python
with LoiLoNote.from_cookies() as client:
    for hit in client.notes.search("数学"):
        print(hit.name)

    results = client.materials.search("数学")
    for document in results.documents:
        print(document.name)
```

検索には realtime extra が必要です。検索対象はアクセス可能な全体であり、授業単位には制限できません。

## API の規則

- リソースは client の属性からアクセスします。
- list は一覧、iter は遅延ページング、get は ID 指定の取得を表します。ノート・提出箱の iter/list は自動ページングに対応します。
- ID といった対象識別子は位置引数、詳細設定はキーワード引数です。
- 確認済みの主要なレスポンスはオブジェクトとして扱えます。オブジェクトの raw で元の JSON フィールドにアクセスできます。
- 未確認の応答は JSONValue として扱います。すべての一覧が自動ページングするわけではありません。
- 通信・権限・認証エラーは SDK の例外として通知されます。

書き込み操作は対象への正当な権限が必要です。[ノート・カード編集](note-editing.md) と [API リファレンス](api-reference.md) を参照してください。
