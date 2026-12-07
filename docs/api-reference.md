# API リファレンス

同期クライアント `LoiLoNote` の公開インターフェースです。[基本的な使い方](usage.md) に実行例があります。

## クライアント

| メソッド | 戻り値・用途 |
| --- | --- |
| LoiLoNote.from_cookies(cookies=None, *, timeout=15.0) | クライアント |
| LoiLoNote.from_browser(cdp_url="http://localhost:9222", *, timeout=15.0) | クライアント |
| LoiLoNote.from_native_login(school_id, user_id, password, *, timeout=15.0) | クライアント（実アカウントでの成功は未検証） |
| client.close() | 接続の終了 |

認証の詳細は [認証ガイド](authentication.md)。with を推奨します。

## Courses

| メソッド | 戻り値 |
| --- | --- |
| client.courses.list() | list[CourseRef] |
| client.courses.get(course_id) | CourseRef |

CourseRef: id, name, raw, notes, assignments。name は未取得の場合 None です。

## Notes

client.notes または course.notes を使用します。

| メソッド | 戻り値 |
| --- | --- |
| list(course_id=None, *, page_size=50, max_items=None, order_by="update_time_asc") | list[NoteRef] |
| iter(course_id=None, *, page_size=50, max_items=None, order_by="update_time_asc") | Iterator[NoteRef] |
| get(note_id, *, course_id=None, editor=None) | NoteDocument |
| download(note_id) | bytes |
| search(text_query) | list[NoteSearchHit]（client.notes のみ） |
| NoteRef.open(*, editor=None) | NoteDocument |

NoteRef: id, name, course_id, raw。get() はノートの本体を取得し、一覧は本体を取得しません。NoteDocument: id, course_id, name, raw（メタデータ）、archive（現在の ZIP）、version（取得または保存済みのリビジョン）、dirty, text, cards。name / raw は必要に応じて取得します。通常の個人ノートのみ編集できます。

## Cards

note.cards は反復・インデックス参照ができるカードコレクションです。

| メソッド | 戻り値 |
| --- | --- |
| list() | list[Card] |
| get(card_id) | Card |
| add_text(text, *, position=None, font_size=30, text_color="#FF000000") | Card |
| edit(card_id, *, background_color=None, position=None) | Card |
| duplicate(card_id, *, position) | 複製したルート Card |
| connect(from_id, to_id) | None |
| disconnect(from_id, to_id) | None |
| nest(card_id, parent_id, *, position=None, scale=1) | None |
| delete(card_id) | None |
| render(card_id, *, fetch_assets=False, font_path=None, max_size=1024) | Pillow Image |

Card: id, kind, text（テキストがない場合 None）。get() は未知の ID に KeyError を返します。カード編集はローカルで行われます。

## ノートの保存・出力

| メソッド | 戻り値 |
| --- | --- |
| note.save() | サーバー応答（未変更なら None） |
| note.discard() | None |
| note.render(*, fetch_assets=False, font_path=None, max_size=1600) | Pillow Image |
| note.pdf(*, card_ids=None, fetch_assets=False, font_path=None, max_size=1024) | bytes |

書き込みには本人の EditorIdentity(user_id, display_name, device_id) と明示的な授業スコープが必要です。保存前のリビジョン確認は非原子的です。[編集の注意事項](note-editing.md) を参照してください。

## Materials

| メソッド | 戻り値 |
| --- | --- |
| client.materials.get(group_id) | MaterialFolderRef |
| client.materials.download(document_id) | bytes |
| client.materials.download_asset(asset_id) | bytes |
| client.materials.search(text_query) | MaterialSearchResults |

MaterialFolderRef / MaterialSearchResults: documents, subfolders, id, name, raw。MaterialDocumentRef: id, name, raw。検索結果の id / name は欠ける場合があります。

## Assignments

client.assignments または course.assignments を使用します。

| メソッド | 戻り値 |
| --- | --- |
| list(course_id=None, *, page_size=50, max_items=None) | list[AssignmentRef] |
| iter(course_id=None, *, page_size=50, max_items=None) | Iterator[AssignmentRef] |

AssignmentRef: id, name, submission_number, raw。サーバーから提供されない項目は None です。授業スコープのない場合は course_id が必要です。

資料、提出箱、検索の結果は Mapping としてキー参照も可能です。JSON へ変換する場合は dict(result) または raw を使用してください。レスポンスの詳細は未確認のものもあるため、実在しない属性を推定しません。

## 例外

APIError（status_code）、UnauthorizedError、ForbiddenError、RateLimitError、AuthenticationError、SessionExpiredError、TransportError、ProtocolError、NoteConflictError。NoteConflictError は保存前にノートのリビジョンが変わっていた場合に発生します。

## エンドポイント一覧

従来の161メソッドは [従来の API 一覧](endpoints.md) に移しました。従来の公開メソッドやファイル編集ヘルパは引き続き利用できます。通知・共同編集・提出の書き込みなどはそちらを参照してください。
