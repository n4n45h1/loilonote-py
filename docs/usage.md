# 基本的な使い方

[インストール](getting-started.md) と [認証](authentication.md) を済ませてから、同期クライアントを使います。

## 授業とノート

```python
from loilonote import LoiLoNote

with LoiLoNote.from_cookies() as client:
    for course in client.courses.list():
        print(course.id, course.name)
        for ref in course.notes.iter(max_items=10):
            print(ref.id, ref.name)
            note = ref.open()
            print(note.text)
```

一覧はメタデータを返し、ノート本体は open() または get() で取得します。list() はリスト、iter() は遅延イテレータです。ノートと提出箱は自動ページングします。大きな一覧には max_items を指定してください。

自主学習ノートは `client.notes.list()`、授業内の個人ノートは `client.notes.list(course_id)` で取得します。ID を指定した `client.notes.get(note_id)` は通常の個人ノートを開きます。ID による読み取りは授業の指定では制限されません。ノート名は一覧から開いた場合は取得済みのメタデータを使い、直接開いた場合は name を参照した時に取得します。

## 提出箱と資料箱

```python
with LoiLoNote.from_cookies() as client:
    course = client.courses.get(course_id)
    for assignment in course.assignments.iter(max_items=10):
        print(assignment.name, assignment.submission_number)

    folder = client.materials.get(group_id)
    for document in folder.documents:
        print(document.id, document.name)
```

course_id と group_id は対象の ID に置き換えてください。既知の項目は属性として扱えます。サーバーの追加フィールドは raw に残ります。未確認の項目は None になることがあります。

## 検索

```python
with LoiLoNote.from_cookies() as client:
    for hit in client.notes.search("数学"):
        print(hit.name, hit.raw)

    results = client.materials.search("数学")
    for document in results.documents:
        print(document.name)
```

検索には realtime extra が必要です。検索は全体が対象です。授業に紐づいた course.notes.search() は利用できません。

## 編集と出力

- [ノート・カード編集](note-editing.md)：ローカル編集と明示的な保存。
- [画像・PDF 出力](rendering.md)：オフライン描画と素材の取得。
- [API リファレンス](api-reference.md)：公開インターフェース、引数、戻り値。
- [従来の API 一覧](endpoints.md)：リソース API にない操作と従来のメソッド。
- [対応状況](compatibility.md)：実アカウント検証と未検証の範囲。
