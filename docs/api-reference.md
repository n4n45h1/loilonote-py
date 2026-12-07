# API リファレンス

## クライアント

`LoiLoNote(session, *, editor=None, timeout=15.0, transport=None)`

- `LoiLoNote.from_cookies(cookies=None, *, editor=None, timeout=15.0, transport=None)`
- `LoiLoNote.from_browser(cdp_url="http://localhost:9222", *, editor=None, timeout=15.0)`
- `LoiLoNote.from_native_login(school_id, user_id, password, *, editor=None, timeout=15.0, transport=None)`
- `client.close()`

認証は [認証ガイド](authentication.md) を参照してください。

## 主要なリソース

| メソッド | 戻り値 |
| --- | --- |
| client.courses.list(include_all=None) | list[Course] |
| client.courses.get(course_id) | Course |
| client.notes.list(course_id=None, *, page_size=50, max_items=None, order_by="update_time_asc") | list[Note] |
| client.notes.iter(course_id=None, *, page_size=50, max_items=None, order_by="update_time_asc") | Iterator[Note] |
| client.notes.get(note_id, *, course_id=None) | Note |
| client.notes.download(note_id) | bytes |
| client.notes.search(query, *, timeout=15.0) | list[NoteSearchHit] |
| client.materials.get(group_id) | MaterialFolder |
| client.materials.search(query, *, timeout=15.0) | MaterialSearchResults |
| client.assignments.list(course_id=None, *, page_size=50, max_items=None) | list[Assignment] |
| client.assignments.iter(course_id=None, *, page_size=50, max_items=None) | Iterator[Assignment] |
| client.notifications.connect(*, timeout=15.0) | 通知ストリームのコンテキストマネージャ |
| client.sharing.connect_course(course_id) | 共同編集接続 |
| client.sharing.connect_note(note_id) | 共同編集接続 |

Course は id、name、raw、notes、assignments を持ちます。course.notes と course.assignments は授業スコープを引き継ぎます。Notes の一覧の course_id を省略すると自主学習が対象になります。検索は全体検索です。

Note は id、course_id、name、raw、archive、version、dirty、text、cards を持ちます。メタデータや本体は必要に応じて取得します。

Card は id、kind、text、raw を持ちます。Assignment は id、name、submission_number、raw、MaterialFolder と MaterialSearchResults は documents、subfolders、id、name、raw、MaterialDocument と NoteSearchHit は id、name、raw を持ちます。サーバーに存在しない項目は None となる場合があります。

## Note

| メソッド | 戻り値 |
| --- | --- |
| note.save() | JSONValue（未変更なら None） |
| note.discard() | None |
| note.render(*, fetch_assets=False, font_path=None, max_size=1600) | Pillow Image |
| note.pdf(*, card_ids=None, fetch_assets=False, font_path=None, max_size=1024) | bytes |
| note.export() | bytes（保存済みノートと素材の ZIP） |

## Cards

| メソッド | 戻り値 |
| --- | --- |
| note.cards.list() | list[Card] |
| note.cards.get(card_id) | Card |
| note.cards.add_text(text, *, position=None, font_size=30, text_color="#FF000000") | Card |
| note.cards.edit(card_id, *, background_color=None, position=None) | Card |
| note.cards.duplicate(card_id, *, position) | Card |
| note.cards.connect(from_id, to_id) | None |
| note.cards.disconnect(from_id, to_id) | None |
| note.cards.nest(card_id, parent_id, *, position=None, scale=1) | Card |
| note.cards.delete(card_id) | None |
| note.cards.add_asset(asset_id, *, kind, extension, position, size=(1024, 768), duration=5, page_index=0) | Card |
| note.cards.add_photo(image, *, position) | Card |
| note.cards.add_quiz(quiz_id, *, preset, position) | Card |
| note.cards.add_recording(card_id, audio, *, format="wav", duration=None, replace=False) | Card |
| note.cards.add_stroke(card_id, points, color, width, *, tool="pencil") | Card |
| note.cards.download_asset(card_id, *, source="content") | bytes |
| note.cards.render(card_id, *, fetch_assets=False, font_path=None, max_size=1024) | Pillow Image |

書き込みには本人の Editor と対象への権限が必要です。[ノート・カード編集](note-editing.md) を参照してください。

## 共通の型と例外

- Identifier: int または str。
- JSONValue: JSON の値。応答スキーマが未確認の場合はこの型を使用します。
- Editor(user_id, display_name, device_id): 編集者情報。
- Upload(filename, content, content_type="application/octet-stream"): アップロード用バイナリ。
- Download: content、revision、next_page_key。
- NoteHeaders: version、author_id、device_id。
- APIError（status_code）、UnauthorizedError、ForbiddenError、RateLimitError、AuthenticationError、SessionExpiredError、TransportError、ProtocolError、NoteConflictError。

## その他のリソースメソッド

以下は機能別のメソッド一覧です。書き込みは対象への権限が必要です。GET でも状態変更を伴う場合があります。応答の型が未確認の場合は JSONValue として扱います。[動作確認状況](verification.md) を参照してください。

### client.courses

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `list_closed_years()` | `JSONValue` | GET |
| `list_closed(year: int, *, include_all: bool \| None = None)` | `JSONValue` | GET |
| `attributes(*, ids: list[Identifier])` | `JSONValue` | GET |
| `user_status(course_id: Identifier)` | `JSONValue` | GET |
| `teacher_status(course_id: Identifier)` | `JSONValue` | GET |
| `temporary_teachers(course_id: Identifier)` | `JSONValue` | GET |
| `for_subject(subject_id: Identifier)` | `JSONValue` | GET |
| `link(*, subject_id: Identifier, user_group_id: Identifier)` | `JSONValue` | POST |
| `create(*, subject_name: str, user_group_id: Identifier)` | `JSONValue` | POST |
| `attend(course_id: Identifier)` | `JSONValue` | POST |
| `leave()` | `JSONValue` | POST |
| `delete(course_id: Identifier)` | `JSONValue` | DELETE |

### client.users

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `get(user_id: Identifier)` | `JSONValue` | GET |

### client.groups

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `list()` | `JSONValue` | GET |
| `get(group_id: Identifier)` | `JSONValue` | GET |
| `code(group_id: Identifier)` | `JSONValue` | GET |
| `find_by_code(code: str)` | `JSONValue` | GET |
| `create(*, name: str)` | `JSONValue` | POST |
| `join(group_id: Identifier, *, code: str)` | `JSONValue` | POST |
| `delete(group_id: Identifier)` | `JSONValue` | DELETE |

### client.subjects

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `join(subject_id: Identifier)` | `JSONValue` | POST |
| `leave(subject_id: Identifier)` | `JSONValue` | POST |

### client.shared_notes

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `list(*, course_id: Identifier, next_page_key: str \| None = None, limit: int \| None = None, order_by: str \| None = None)` | `JSONValue` | GET |
| `list_trashed(*, course_id: Identifier, next_page_key: str \| None = None)` | `JSONValue` | GET |
| `config()` | `JSONValue` | GET |
| `thumbnail(note_id: Identifier, level: JSONValue)` | `bytes` | GET |
| `restore(*, note_ids: list[Identifier])` | `JSONValue` | POST |
| `share(note_id: Identifier, *, protocol_version: str, teacher_permission: JSONValue, student_permission: JSONValue, note_group_id: Identifier \| None = None, members: JSONValue \| None = None)` | `JSONValue` | POST |
| `create_per_student(*, protocol_version: str, course_id: Identifier, note_group_name: str, teacher_permission: JSONValue, student_permission: JSONValue, data: Upload \| bytes, thumbnails: JSONValue \| None = None)` | `JSONValue` | POST |
| `upload_thumbnails(note_id: Identifier, *, revision: JSONValue, thumbnails: JSONValue)` | `JSONValue` | POST |
| `set_unlocked(course_id: Identifier, *, unlocked: bool, duration: JSONValue \| None = None, shared_note_unlock_finish_at: JSONValue \| None = None)` | `JSONValue` | POST |

### client.notes

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `course_metadata(note_id: Identifier, *, course_id: Identifier \| None = None)` | `JSONValue` | GET |
| `metadata(note_id: Identifier)` | `JSONValue` | GET |
| `headers(note_id: Identifier)` | `NoteHeaders` | HEAD |
| `list_trashed(*, course_id: Identifier \| None = None, next_page_key: str \| None = None)` | `JSONValue` | GET |
| `list_members(note_id: Identifier)` | `JSONValue` | GET |
| `download_snapshot(note_id: Identifier, *, protocol_version: str)` | `Download` | GET |
| `download_snapshot_by_id(note_id: Identifier, snapshot_id: Identifier)` | `bytes` | GET |
| `list_snapshots(note_id: Identifier, *, next_page_key: str \| None = None, limit: int \| None = None, sampling_period: int \| None = None, order_by: str \| None = None, before_updated_at: JSONValue \| None = None, since_updated_at: JSONValue \| None = None)` | `JSONValue` | GET |
| `list_commands(note_id: Identifier, *, card_id: Identifier \| None = None, limit: int \| None = None, before: JSONValue \| None = None, after: JSONValue \| None = None, usernames: JSONValue \| None = None, next_page_key: str \| None = None, language: str \| None = None, include_all: bool \| None = None)` | `JSONValue` | GET |
| `download_commands(note_id: Identifier, *, card_id: Identifier \| None = None, limit: int \| None = None, before: JSONValue \| None = None, after: JSONValue \| None = None, usernames: JSONValue \| None = None, next_page_key: str \| None = None, language: str \| None = None, include_all: bool \| None = None, output_timezone: str \| None = None)` | `Download` | GET |
| `thumbnail(note_id: Identifier, level: JSONValue)` | `bytes` | GET |
| `create_from_archive(*, name: str, version: int, data: Upload \| bytes, course_id: Identifier \| None = None)` | `JSONValue` | POST |
| `import_archive(*, file: Upload \| bytes, course_id: Identifier \| None = None)` | `JSONValue` | POST |
| `copy(*, note_ids: list[Identifier], destination_course_id: Identifier, name_suffix: str \| None = None)` | `JSONValue` | POST |
| `restore(*, note_ids: list[Identifier])` | `JSONValue` | POST |
| `rename(note_id: Identifier, *, name: str)` | `JSONValue` | POST |
| `export_archive(note_id: Identifier, *, assets: JSONValue)` | `bytes` | POST |
| `update_permissions(note_id: Identifier, *, student_permission: JSONValue \| None = None, teacher_permission: JSONValue \| None = None)` | `JSONValue` | PATCH |
| `delete(note_id: Identifier)` | `JSONValue` | DELETE |
| `add_members(note_id: Identifier, *, permissions: JSONValue)` | `JSONValue` | POST |
| `remove_members(note_id: Identifier, *, user_ids: list[Identifier])` | `JSONValue` | POST |
| `update_members(note_id: Identifier, *, permissions: JSONValue)` | `JSONValue` | PATCH |
| `leave(note_id: Identifier)` | `JSONValue` | POST |
| `create_snapshot(note_id: Identifier, *, protocol_version: str, revision: JSONValue, file: Upload \| bytes)` | `JSONValue` | POST |
| `delete_snapshots(note_id: Identifier, *, before_id: Identifier \| None = None, after_id: Identifier \| None = None)` | `JSONValue` | POST |
| `upload_thumbnails(note_id: Identifier, *, version: int, thumbnails: JSONValue)` | `JSONValue` | POST |
| `move_to_group(note_id: Identifier, *, note_group_id: Identifier)` | `JSONValue` | PUT |
| `remove_from_group(note_id: Identifier)` | `JSONValue` | DELETE |

### client.note_groups

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `get(group_id: Identifier)` | `JSONValue` | GET |
| `list_notes(group_id: Identifier, *, next_page_key: str \| None = None, limit: int \| None = None, order_by: str \| None = None)` | `JSONValue` | GET |
| `create(*, note_group_name: str, course_id: Identifier, is_shared: bool)` | `JSONValue` | POST |
| `rename(group_id: Identifier, *, name: str)` | `JSONValue` | POST |
| `restore(group_id: Identifier)` | `JSONValue` | POST |
| `update_permissions(group_id: Identifier, *, student_permission: JSONValue)` | `JSONValue` | POST |
| `delete(group_id: Identifier)` | `JSONValue` | DELETE |

### client.materials

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `list_shared_subjects(course_id: Identifier, *, next_page_key: str \| None = None)` | `JSONValue` | GET |
| `path(group_id: Identifier)` | `JSONValue` | GET |
| `list_trashed(*, root_group_id: Identifier, limit: int \| None = None, next_page_key: str \| None = None)` | `JSONValue` | GET |
| `create(group_id: Identifier, *, name: str)` | `JSONValue` | POST |
| `rename(group_id: Identifier, *, name: str)` | `JSONValue` | POST |
| `restore(group_id: Identifier, *, restore_to: JSONValue)` | `JSONValue` | POST |
| `copy(*, document_group_ids: list[Identifier], destination: JSONValue)` | `JSONValue` | POST |
| `move(*, document_group_ids: list[Identifier], destination: JSONValue)` | `JSONValue` | POST |
| `delete(*, document_group_ids: list[Identifier])` | `JSONValue` | POST |
| `add_asset(*, group_id: Identifier, asset: JSONValue, name: str)` | `JSONValue` | POST |

### client.documents

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `path(document_id: Identifier)` | `JSONValue` | GET |
| `list_trashed(*, root_group_id: Identifier, limit: int \| None = None, next_page_key: str \| None = None)` | `JSONValue` | GET |
| `download(document_id: Identifier)` | `bytes` | GET |
| `download_latest_edit(document_id: Identifier, *, protocol_version: str)` | `Download` | GET |
| `layer(document_id: Identifier, layer: str, index: int, *, after_generation: int)` | `JSONValue` | GET |
| `layer_snapshot(document_id: Identifier, layer: str, snapshot_id: Identifier)` | `JSONValue` | GET |
| `layer_snapshot_page(document_id: Identifier, layer: str, snapshot_id: Identifier, index: int)` | `JSONValue` | GET |
| `thumbnail(document_id: Identifier, index: int, size: str)` | `bytes` | GET |
| `snapshot_thumbnail(document_id: Identifier, snapshot_id: Identifier, index: int, size: str)` | `bytes` | GET |
| `annotation_thumbnail(document_id: Identifier, index: int, size: str)` | `bytes` | GET |
| `annotation_snapshot_thumbnail(document_id: Identifier, snapshot_id: Identifier, index: int, size: str)` | `bytes` | GET |
| `rename(document_id: Identifier, *, name: str)` | `JSONValue` | POST |
| `restore(document_id: Identifier, *, restore_to: JSONValue)` | `JSONValue` | POST |
| `copy(*, document_ids: list[Identifier], destination: JSONValue)` | `JSONValue` | POST |
| `move(*, document_ids: list[Identifier], destination: JSONValue)` | `JSONValue` | POST |
| `delete(*, document_ids: list[Identifier])` | `JSONValue` | POST |
| `import_archive(*, group_id: Identifier, file: Upload \| bytes)` | `JSONValue` | POST |
| `export_archive(document_id: Identifier, *, assets: JSONValue \| None = None)` | `bytes` | POST |
| `upload(*, group_id: Identifier, name: str, generic_file_id: Identifier, assets: JSONValue, thumbnails: JSONValue, annotation_thumbnails: JSONValue \| None = None)` | `JSONValue` | POST |
| `update_layer(document_id: Identifier, layer: str, index: int, *, version: int \| None = None, ignore_base: bool \| None = None, garbage: JSONValue \| None = None, contents: JSONValue \| None = None, canvas: JSONValue \| None = None)` | `JSONValue` | PATCH |
| `create_snapshot(document_id: Identifier, *, protocol_version: str, revision: JSONValue, file: Upload \| bytes, outdated_thumbnails: JSONValue \| None = None)` | `JSONValue` | POST |
| `upload_thumbnail(document_id: Identifier, index: int, *, data: Upload \| bytes, revision: JSONValue \| None = None, generation: int \| None = None)` | `JSONValue` | POST |
| `upload_annotation_thumbnail(document_id: Identifier, index: int, *, data: Upload \| bytes, generation: int \| None = None)` | `JSONValue` | POST |

### client.assets

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `download(asset_id: Identifier)` | `bytes` | GET |
| `get(asset_id: Identifier)` | `JSONValue` | GET |
| `metadata(asset_id: Identifier)` | `JSONValue` | GET |
| `page_metadata(asset_id: Identifier, index: int)` | `JSONValue` | GET |
| `thumbnail(asset_id: Identifier, index: int, size: str)` | `bytes` | GET |
| `upload_file(*, extension: str, content: bytes, content_type: str \| None = None)` | `JSONValue` | POST |
| `create(*, generic_file_id: Identifier, page_count: int, metadata: JSONValue, thumbnails: JSONValue)` | `JSONValue` | POST |
| `update(asset_id: Identifier, *, metadata: JSONValue, thumbnails: JSONValue)` | `JSONValue` | PUT |

### client.timeline

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `list(course_id: Identifier, *, count: int \| None = None, before: JSONValue \| None = None, after: JSONValue \| None = None, omit_submission_related: bool \| None = None)` | `JSONValue` | GET |
| `unread_count(course_id: Identifier)` | `JSONValue` | GET |
| `list_reservations(*, course_id: Identifier \| None = None, next_page_key: str \| None = None, limit: int \| None = None, order_by: str \| None = None)` | `JSONValue` | GET |
| `send(course_id: Identifier, *, data: Upload \| bytes, send_to: JSONValue, thumbnails: JSONValue, annotation_thumbnails: JSONValue, send_at: JSONValue \| None = None)` | `JSONValue` | POST |
| `reply_with_remark(document_id: Identifier, *, thumbnails: JSONValue \| None = None, annotation_thumbnails: JSONValue \| None = None, with_remark: bool \| None = None)` | `JSONValue` | POST |
| `reply(document_id: Identifier, *, revision: JSONValue, data: Upload \| bytes, thumbnails: JSONValue \| None = None)` | `JSONValue` | POST |
| `update_reservation(reservation_id: Identifier, *, send_to: JSONValue, send_at: JSONValue)` | `JSONValue` | PATCH |
| `delete_reservation(reservation_id: Identifier)` | `JSONValue` | DELETE |
| `delete(course_id: Identifier, entry_id: Identifier)` | `JSONValue` | DELETE |

### client.assignments

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `get(submission_number: Identifier, *, course_id: Identifier \| None = None)` | `JSONValue` | GET |
| `is_submitted(submission_number: Identifier, *, course_id: Identifier \| None = None)` | `JSONValue` | GET |
| `list_answers(submission_number: Identifier, *, course_id: Identifier \| None = None, next_page_key: str \| None = None, limit: int \| None = None)` | `JSONValue` | GET |
| `list_active(*, course_ids: list[Identifier])` | `JSONValue` | GET |
| `list_history(submission_number: Identifier, author_id: Identifier, *, course_id: Identifier \| None = None, limit: int \| None = None, before_generation: int \| None = None)` | `JSONValue` | GET |
| `history_attributes(submission_number: Identifier, author_id: Identifier, *, course_id: Identifier \| None = None)` | `JSONValue` | GET |
| `submit(submission_number: Identifier, *, data: Upload \| bytes, thumbnails: JSONValue, annotation_thumbnails: JSONValue, course_id: Identifier \| None = None)` | `JSONValue` | POST |
| `create(*, course_id: Identifier \| None = None, submission_message: str \| None = None, expiry: JSONValue \| None = None, hide_author: bool \| None = None, reveal_answer: bool \| None = None, preparation: bool \| None = None, real_time_feedback: bool \| None = None, document_edit_method: JSONValue \| None = None, open_at: JSONValue \| None = None)` | `JSONValue` | POST |
| `update(submission_id: Identifier, *, course_id: Identifier \| None = None, submission_message: str \| None = None, expiry: JSONValue \| None = None, hide_author: bool \| None = None, reveal_answer: bool \| None = None, preparation: bool \| None = None, real_time_feedback: bool \| None = None, document_edit_method: JSONValue \| None = None, open_at: JSONValue \| None = None)` | `JSONValue` | PATCH |
| `delete(submission_id: Identifier, *, course_id: Identifier \| None = None)` | `JSONValue` | DELETE |

### client.screen

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `state(course_id: Identifier)` | `JSONValue` | GET |
| `readiness(course_id: Identifier, session_id: Identifier)` | `JSONValue` | GET |
| `lock(course_id: Identifier, *, duration: JSONValue \| None = None)` | `JSONValue` | POST |
| `unlock(course_id: Identifier)` | `JSONValue` | POST |
| `set_tunnel_enabled(course_id: Identifier, *, enabled: bool, duration: JSONValue \| None = None, autolock_tunnel_at: JSONValue \| None = None)` | `JSONValue` | POST |
| `start(course_id: Identifier, *, payload: Mapping[str, JSONValue])` | `JSONValue` | POST |
| `upload_document(course_id: Identifier, *, assets: JSONValue, page_count: int, data: Upload \| bytes)` | `JSONValue` | POST |
| `update(course_id: Identifier, session_id: Identifier, *, payload: Mapping[str, JSONValue])` | `JSONValue` | PATCH |
| `set_ready(course_id: Identifier, session_id: Identifier, *, state: bool)` | `JSONValue` | POST |
| `keep_alive(course_id: Identifier, session_id: Identifier, *, expiration: JSONValue)` | `JSONValue` | POST |
| `stop(course_id: Identifier, session_id: Identifier)` | `JSONValue` | DELETE |

### client.notifications

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `list(*, course_id: Identifier \| None = None)` | `JSONValue` | GET |
| `mark_read(*, selection: JSONValue)` | `JSONValue` | DELETE |
| `register(*, token: str, platform: str, attributes: JSONValue, lang: str, timezone: str)` | `JSONValue` | POST |
| `notify_background()` | `JSONValue` | GET |
| `set_web_token(*, token: str)` | `JSONValue` | POST |

### client.account

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `change_password(*, old_password: str, new_password: str, new_password_confirmation: str, language: str)` | `JSONValue` | POST |
| `update_web_password(*, payload: Mapping[str, JSONValue])` | `JSONValue` | POST |
| `link_preview(*, url: str)` | `JSONValue` | POST |

### client.quizzes

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `get_cover(quiz_id: Identifier)` | `JSONValue` | GET |
| `create(*, preset: str)` | `JSONValue` | POST |
| `merge(*, quiz_ids: list[Identifier], preset: str)` | `JSONValue` | POST |
| `fork(quiz_id: Identifier)` | `JSONValue` | POST |

### client.attendance

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `get_cover(attendance_id: Identifier)` | `JSONValue` | GET |
| `create()` | `JSONValue` | POST |
| `fork(attendance_id: Identifier)` | `JSONValue` | POST |

### client.sharing

| メソッド | 戻り値 | HTTP |
| --- | --- | --- |
| `list_note_commands(note_id: Identifier, *, start: JSONValue \| None = None, end: JSONValue \| None = None, count: int \| None = None)` | `JSONValue` | GET |
| `list_document_commands(document_id: Identifier, *, start: JSONValue \| None = None, end: JSONValue \| None = None, count: int \| None = None)` | `JSONValue` | GET |
