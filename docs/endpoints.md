# 従来の API 一覧

通常の操作は [API リファレンス](api-reference.md) のリソース API を推奨します。以下は従来のメソッドを利用する場合の仕様です。

`LoiLoNote` は同期クライアントです。`with` で利用すると通信リソースを閉じられます。

```python
from loilonote import LoiLoNote

with LoiLoNote.from_cookies() as client:
    page = client.list_notes(course_id="self-study", limit=20)
    for note in page.get("notes", []):
        print(note["name"])
```

## クライアントと共通ルール

- 認証: `from_browser(cdp_url=...)`、`from_cookies(cookies=...)`、`from_native_login(school_id, user_id, password)`。詳細は [認証](authentication.md)。
- パスに含まれる ID は位置引数またはキーワード引数、その他はキーワード引数です。
- `next_page_key` がある一覧は同じ引数で次のページを取得できます。
- バイナリの入力は `Upload(filename, content, content_type)` または `bytes`。raw エンコーディングの `content` は `bytes` のみです。
- `bytes` はバイナリ、`download` は `Download`（`.content` など）、`note_headers` は `NoteHeaders`、`key:...` は JSON の指定フィールド、`optional_json` は対象なしで `None` を返します。型定義は [models.py](../loilonote/models.py) を参照してください。
- 必須・任意の列は実装上の引数定義を示します。一部は既定値や操作固有の制約があり、実サービス側の必要条件を網羅するものではありません。
- HTTP メソッドは読み取り専用かどうかを保証しません。送信・提出・共有・削除・アカウント操作は実データを変更し得ます。権限と [検証状況](compatibility.md) を確認してください。

## エンドポイント一覧

以下は [エンドポイント定義](../loilonote/_operations.py) から整理した 161 メソッドです。引数の詳細は `help(client.list_notes)` などでも確認できます。

### 授業・ユーザー・グループ

| メソッド | HTTP | 必須引数 | 任意引数 | 戻り値 / 形式 |
| --- | --- | --- | --- | --- |
| `list_courses` | GET | — | `all` | `list[CourseGroup]` |
| `list_closed_years` | GET | — | — | `json` |
| `list_closed_courses` | GET | `year` | `all` | `json` |
| `get_course` | GET | `course_id` | `has_graduated_student` | `json` |
| `get_courses_attributes` | GET | `ids` | — | `json` |
| `get_course_user_status` | GET | `course_id` | — | `json` |
| `get_course_teacher_status` | GET | `course_id` | — | `json` |
| `get_course_temporary_teachers` | GET | `course_id` | — | `json` |
| `list_subject_courses` | GET | `subject_id` | — | `json` |
| `get_user` | GET | `user_id` | — | `json` |
| `list_user_groups` | GET | — | — | `json` |
| `get_user_group` | GET | `group_id` | — | `json` |
| `get_user_group_code` | GET | `group_id` | — | `key:code` |
| `get_user_group_by_code` | GET | `code` | — | `json` |
| `link_course` | POST | `subject_id`, `user_group_id` | — | `json` |
| `create_course` | POST | `subject_name`, `user_group_id` | — | `json` |
| `attend_course` | POST | `course_id` | — | `json` |
| `leave_course` | POST | — | — | `json` |
| `delete_course` | DELETE | `course_id` | — | `json` |
| `create_user_group` | POST | `name` | — | `json` |
| `join_user_group` | POST | `group_id`, `code` | — | `json` |
| `delete_user_group` | DELETE | `group_id` | — | `json` |
| `join_subject` | POST | `subject_id` | — | `json` |
| `leave_subject` | POST | `subject_id` | — | `json` |

### ノート・共有・履歴

| メソッド | HTTP | 必須引数 | 任意引数 | 戻り値 / 形式 |
| --- | --- | --- | --- | --- |
| `list_notes` | GET | `course_id` | `next_page_key`, `limit`, `order_by` | `NotePage` |
| `list_shared_notes` | GET | `course_id` | `next_page_key`, `limit`, `order_by` | `SharedNotePage` |
| `get_course_note` | GET | `course_id`, `note_id` | — | `json` |
| `get_note_info` | GET | `note_id` | — | `json` |
| `download_note` | GET | `note_id` | — | `bytes` |
| `get_note_headers` | HEAD | `note_id` | — | `note_headers` |
| `get_note_group` | GET | `group_id` | — | `json` |
| `list_note_group_notes` | GET | `group_id` | `next_page_key`, `limit`, `order_by` | `json` |
| `list_trashed_notes` | GET | `course_id` | `next_page_key` | `json` |
| `list_trashed_shared_notes` | GET | `course_id` | `next_page_key` | `json` |
| `list_note_members` | GET | `note_id` | — | `json` |
| `get_share_work_config` | GET | — | — | `json` |
| `download_note_snapshot` | GET | `note_id`, `protocol_version` | — | `download:loilo_note_revision` |
| `download_note_snapshot_by_id` | GET | `note_id`, `snapshot_id` | — | `bytes` |
| `list_note_snapshot_history` | GET | `note_id` | `next_page_key`, `limit`, `sampling_period`, `order_by`, `before_updated_at`, `since_updated_at` | `json` |
| `list_note_command_logs` | GET | `note_id` | `card_id`, `limit`, `before`, `after`, `usernames`, `next_page_key`, `language`, `include_all` | `json` |
| `download_note_command_logs` | GET | `note_id` | `card_id`, `limit`, `before`, `after`, `usernames`, `next_page_key`, `language`, `include_all`, `output_timezone` | `download` |
| `get_note_thumbnail` | GET | `note_id`, `level` | — | `bytes` |
| `get_shared_note_thumbnail` | GET | `note_id`, `level` | — | `bytes` |
| `create_note` | POST | `name`, `version`, `data` | `course_id` | `json` |
| `upload_note` | POST | `id`, `version`, `data`, `assets` | `course_id` | `json` |
| `import_note` | POST | `file` | `course_id` | `json` |
| `copy_notes` | POST | `note_ids`, `destination_course_id` | `name_suffix` | `json` |
| `restore_notes` | POST | `note_ids` | — | `json` |
| `restore_shared_notes` | POST | `note_ids` | — | `json` |
| `rename_note` | POST | `note_id`, `name` | — | `json` |
| `export_note` | POST | `note_id`, `assets` | — | `bytes` |
| `make_note_shared` | POST | `note_id`, `protocol_version`, `teacher_permission`, `student_permission` | `note_group_id`, `members` | `json` |
| `create_shared_notes_per_student` | POST | `protocol_version`, `course_id`, `note_group_name`, `teacher_permission`, `student_permission`, `data` | `thumbnails` | `json` |
| `update_note_info` | PATCH | `note_id` | `student_permission`, `teacher_permission` | `json` |
| `delete_note` | DELETE | `note_id` | — | `json` |
| `add_note_permissions` | POST | `note_id`, `permissions` | — | `json` |
| `remove_note_permissions` | POST | `note_id`, `user_ids` | — | `json` |
| `update_note_permissions` | PATCH | `note_id`, `permissions` | — | `json` |
| `leave_note` | POST | `note_id` | — | `json` |
| `create_note_snapshot` | POST | `note_id`, `protocol_version`, `revision`, `file` | — | `json` |
| `delete_note_snapshot_history` | POST | `note_id` | `before_id`, `after_id` | `json` |
| `upload_note_thumbnails` | POST | `note_id`, `version`, `thumbnails` | — | `json` |
| `upload_shared_note_thumbnails` | POST | `note_id`, `revision`, `thumbnails` | — | `json` |
| `set_shared_note_unlocked` | POST | `course_id`, `unlocked` | `duration`, `shared_note_unlock_finish_at` | `json` |
| `create_note_group` | POST | `note_group_name`, `course_id`, `is_shared` | — | `json` |
| `rename_note_group` | POST | `group_id`, `name` | — | `json` |
| `restore_note_group` | POST | `group_id` | — | `json` |
| `update_group_note_permissions` | POST | `group_id`, `student_permission` | — | `json` |
| `delete_note_group` | DELETE | `group_id` | — | `json` |
| `move_note_to_group` | PUT | `note_id`, `note_group_id` | — | `json` |
| `move_note_out_of_group` | DELETE | `note_id` | — | `json` |

### 資料箱・ファイル・アセット

| メソッド | HTTP | 必須引数 | 任意引数 | 戻り値 / 形式 |
| --- | --- | --- | --- | --- |
| `list_shared_material_subjects` | GET | `course_id` | `next_page_key` | `json` |
| `get_material_folder` | GET | `group_id` | — | `MaterialFolder` |
| `get_material_folder_path` | GET | `group_id` | — | `json` |
| `get_document_path` | GET | `document_id` | — | `json` |
| `list_trashed_material_folders` | GET | `root_group_id` | `limit`, `next_page_key` | `json` |
| `list_trashed_documents` | GET | `root_group_id` | `limit`, `next_page_key` | `json` |
| `download_document` | GET | `document_id` | — | `bytes` |
| `download_document_latest_edit` | GET | `document_id`, `protocol_version` | — | `download:loilo_document_revision` |
| `get_document_layer` | GET | `document_id`, `layer`, `index`, `after_generation` | — | `json` |
| `get_document_layer_snapshot` | GET | `document_id`, `layer`, `snapshot_id` | — | `json` |
| `get_document_layer_snapshot_page` | GET | `document_id`, `layer`, `snapshot_id`, `index` | — | `json` |
| `download_asset` | GET | `asset_id` | — | `bytes` |
| `get_asset_info` | GET | `asset_id` | — | `json` |
| `get_asset_metadata` | GET | `asset_id` | — | `json` |
| `get_asset_page_metadata` | GET | `asset_id`, `index` | — | `json` |
| `get_asset_thumbnail` | GET | `asset_id`, `index`, `size` | — | `bytes` |
| `get_document_thumbnail` | GET | `document_id`, `index`, `size` | — | `bytes` |
| `get_document_snapshot_thumbnail` | GET | `document_id`, `snapshot_id`, `index`, `size` | — | `bytes` |
| `get_document_annotation_thumbnail` | GET | `document_id`, `index`, `size` | — | `bytes` |
| `get_document_annotation_snapshot_thumbnail` | GET | `document_id`, `snapshot_id`, `index`, `size` | — | `bytes` |
| `create_material_folder` | POST | `group_id`, `name` | — | `json` |
| `rename_material_folder` | POST | `group_id`, `name` | — | `json` |
| `rename_document` | POST | `document_id`, `name` | — | `json` |
| `restore_material_folder` | POST | `group_id`, `restore_to` | — | `json` |
| `restore_document` | POST | `document_id`, `restore_to` | — | `json` |
| `copy_material_folders` | POST | `document_group_ids`, `destination` | — | `json` |
| `copy_documents` | POST | `document_ids`, `destination` | — | `json` |
| `move_material_folders` | POST | `document_group_ids`, `destination` | — | `json` |
| `move_documents` | POST | `document_ids`, `destination` | — | `json` |
| `delete_material_folders` | POST | `document_group_ids` | — | `json` |
| `delete_documents` | POST | `document_ids` | — | `json` |
| `import_document` | POST | `group_id`, `file` | — | `json` |
| `export_document` | POST | `document_id` | `assets` | `bytes` |
| `upload_material_document` | POST | `group_id`, `name`, `generic_file_id`, `assets`, `thumbnails` | `annotation_thumbnails` | `json` |
| `add_asset_to_material_box` | POST | `group_id`, `asset`, `name` | — | `json` |
| `update_document_layer` | PATCH | `document_id`, `layer`, `index` | `version`, `ignore_base`, `garbage`, `contents`, `canvas` | `json` |
| `create_document_edit_snapshot` | POST | `document_id`, `protocol_version`, `revision`, `file` | `outdated_thumbnails` | `json` |
| `upload_document_thumbnail` | POST | `document_id`, `index`, `data` | `revision`, `generation` | `json` |
| `upload_document_annotation_thumbnail` | POST | `document_id`, `index`, `data` | `generation` | `json` |
| `upload_generic_file` | POST | `extension`, `content` | `content_type` | `json` |
| `create_asset` | POST | `generic_file_id`, `page_count`, `metadata`, `thumbnails` | — | `key:result` |
| `update_asset_metadata` | PUT | `asset_id`, `metadata`, `thumbnails` | — | `json` |

### タイムライン・提出

| メソッド | HTTP | 必須引数 | 任意引数 | 戻り値 / 形式 |
| --- | --- | --- | --- | --- |
| `list_timeline` | GET | `course_id` | `count`, `before`, `after`, `omit_submission_related` | `TimelinePage` |
| `get_timeline_unread_count` | GET | `course_id` | — | `key:count` |
| `list_send_reservations` | GET | — | `course_id`, `next_page_key`, `limit`, `order_by` | `json` |
| `send_document` | POST | `course_id`, `data`, `send_to`, `thumbnails`, `annotation_thumbnails` | `send_at` | `json` |
| `reply_to_document_v2` | POST | `document_id` | `thumbnails`, `annotation_thumbnails`, `with_remark` | `reply_v2` |
| `reply_to_document` | POST | `document_id`, `revision`, `data` | `thumbnails` | `json` |
| `update_send_reservation` | PATCH | `reservation_id`, `send_to`, `send_at` | — | `json` |
| `delete_send_reservation` | DELETE | `reservation_id` | — | `json` |
| `delete_timeline_entry` | DELETE | `course_id`, `entry_id` | — | `json` |
| `list_submissions` | GET | `course_id` | `next_page_key`, `limit` | `SubmissionPage` |
| `get_submission_info` | GET | `course_id`, `submission_number` | — | `json` |
| `is_submitted` | GET | `course_id`, `submission_number` | — | `key:result` |
| `list_submission_answers` | GET | `course_id`, `submission_number` | `next_page_key`, `limit` | `json` |
| `list_active_submission_messages` | GET | `course_ids` | — | `json` |
| `list_submission_history` | GET | `course_id`, `submission_number`, `author_id` | `limit`, `before_generation` | `json` |
| `get_submission_history_attributes` | GET | `course_id`, `submission_number`, `author_id` | — | `json` |
| `submit_document` | POST | `course_id`, `submission_number`, `data`, `thumbnails`, `annotation_thumbnails` | — | `json` |
| `create_submission` | POST | `course_id` | `submission_message`, `expiry`, `hide_author`, `reveal_answer`, `preparation`, `real_time_feedback`, `document_edit_method`, `open_at` | `json` |
| `update_submission` | PATCH | `course_id`, `submission_id` | `submission_message`, `expiry`, `hide_author`, `reveal_answer`, `preparation`, `real_time_feedback`, `document_edit_method`, `open_at` | `json` |
| `delete_submission` | DELETE | `course_id`, `submission_id` | — | `json` |

### 画面共有・通知・アカウント

| メソッド | HTTP | 必須引数 | 任意引数 | 戻り値 / 形式 |
| --- | --- | --- | --- | --- |
| `get_screen_sharing_state` | GET | `course_id` | — | `optional_json` |
| `get_screen_sharing_readiness` | GET | `course_id`, `session_id` | — | `json` |
| `lock_screen` | POST | `course_id` | `duration` | `json` |
| `unlock_screen` | POST | `course_id` | — | `json` |
| `set_tunnel_enabled` | POST | `course_id`, `enabled` | `duration`, `autolock_tunnel_at` | `json` |
| `start_screen_sharing` | POST | `course_id`, `payload` | — | `json` |
| `upload_screen_sharing_document` | POST | `course_id`, `assets`, `page_count`, `data` | — | `json` |
| `update_screen_sharing` | PATCH | `course_id`, `session_id`, `payload` | — | `json` |
| `set_screen_sharing_ready` | POST | `course_id`, `session_id`, `state` | — | `json` |
| `keep_screen_sharing_alive` | POST | `course_id`, `session_id`, `expiration` | — | `json` |
| `stop_screen_sharing` | DELETE | `course_id`, `session_id` | — | `json` |
| `list_mobile_pushes` | GET | — | `course_id` | `json` |
| `mark_mobile_pushes_read` | DELETE | `selection` | — | `json` |
| `register_mobile_push` | POST | `token`, `platform`, `attributes`, `lang`, `timezone` | — | `json` |
| `notify_background` | GET | — | — | `json` |
| `change_password` | POST | `old_password`, `new_password`, `new_password_confirmation`, `language` | — | `json` |
| `web_update_password` | POST | `payload` | — | `json` |
| `web_set_push_token` | POST | `token` | — | `json` |
| `get_ogp_metadata` | POST | `url` | — | `key:page` |

### 小テスト・出席・共同編集ログ

| メソッド | HTTP | 必須引数 | 任意引数 | 戻り値 / 形式 |
| --- | --- | --- | --- | --- |
| `get_quiz_cover` | GET | `quiz_id` | — | `json` |
| `create_quiz` | POST | `preset` | — | `json` |
| `merge_quizzes` | POST | `quizIds`, `preset` | — | `json` |
| `fork_quiz` | POST | `quiz_id` | — | `key:quizId` |
| `get_attendance_cover` | GET | `attendance_id` | — | `json` |
| `create_attendance` | POST | — | — | `json` |
| `fork_attendance` | POST | `attendance_id` | — | `key:attendanceId` |
| `list_share_note_commands` | GET | `note_id` | `start`, `end`, `count` | `key:commands` |
| `list_share_document_commands` | GET | `document_id` | `start`, `end`, `count` | `key:commands` |

## リアルタイム・補助 API

| メソッド | 機能 |
| --- | --- |
| `search_notes(text_query, *, timeout=15.0)` | ノート検索 |
| `search_materials(text_query, *, timeout=15.0)` | 資料検索 |
| `connect_notifications(*, timeout=15.0)` | 通知 WebSocket のコンテキストマネージャ |
| `connect_share(scope, **room)` | Socket.IO の共有接続（実機送受信未検証） |
| `authenticate_app(app_id)` | 補助サービス認証（トークンを外部に出さないこと） |
| `app_endpoints` | 補助サービス接続先のプロパティ |
| `close()` | クライアント終了 |

検索・通知・共有には `realtime` extra が必要です。

## ノート操作ヘルパ

- `add_text_card`、`edit_card`、`add_asset_card`、`connect_cards`、`disconnect_cards`、`duplicate_card`、`delete_card`、`nest_card`、`add_stroke`、`add_photo_card`、`add_card_recording`、`add_quiz_card`、`download_card_asset`、`export_note_archive`：[ノート編集](note-editing.md)
- `render_card`、`render_note`、`render_note_pdf`：[描画ガイド](rendering.md)
