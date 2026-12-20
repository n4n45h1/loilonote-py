# 動作確認状況

個別の通信・編集処理の実測記録です。SDK 全体を実アカウントで再検証したわけではありません。表中の操作名は内部プロトコルの識別子です。公開メソッドの名前と引数は [API リファレンス](api-reference.md) を参照してください。

## 実アカウント検証

Google ログイン済み Chrome と生徒アカウント1件で確認した結果です。別ロールやすべての引数の組み合わせは未検証です。

| 結果 | メソッドと確認内容 |
| --- | --- |
| 認証・授業・ユーザー | Chrome からのセッション取得、`list_courses`、`list_closed_years`、`list_closed_courses`、`get_course`、`get_course_user_status`、`get_course_teacher_status`、`get_course_temporary_teachers`、`get_user`（本人）、`get_user_group`（所属グループ）。 |
| ノート・添付 | `list_notes`（授業・自主学習）、`list_shared_notes`、`list_trashed_notes`（自主学習）、`get_course_note`、`get_note_info`、`get_note_headers`、`download_note`（ZIP の `header`、`version`、`body` を確認）、`download_asset`（ZIP）、`get_asset_info`、`get_asset_metadata`、`get_asset_thumbnail`（画像バイナリ）。 |
| 資料箱 | `list_shared_material_subjects`、`get_material_folder`、`get_material_folder_path`、`list_trashed_material_folders`、`list_trashed_documents`（ごみ箱は個人ルートで成功）。 |
| 通知・その他 | `list_timeline`、`get_timeline_unread_count`、`list_mobile_pushes`、`get_share_work_config`、`get_ogp_metadata`（公開 LoiLo URL）、`get_screen_sharing_state`（配信なしの 404 を `None` として返す。配信中はモックのみ）。画面共有は開始していません。 |
| 検索・リアルタイム | `authenticate_app`（検索・通知）、`search_notes`、`search_materials`（WebSocket で応答を受信）、`connect_notifications`（接続し、自分のテストノートへの購読を送信。イベント受信は未確認）。 |
| 書き込み | `create_note`、`rename_note`、`upload_note`、`delete_note`。自主学習ノートだけを作成・改名・更新（バージョン2を確認）。作成した2件は通常削除して一覧から消え、本人のごみ箱に移ったことを確認。完全削除は確認していません。 |
| 追加確認：授業・素材 | `get_courses_attributes(ids=[course_id, another_course_id])` は成功。単一のスカラーやカンマ区切りではなく、JSON 配列を送ります。`get_note_thumbnail` は本人の自主学習ノートで `small` と `medium`、`get_asset_page_metadata` は写真・PDF・音声のページ `0`、`get_quiz_cover` は本人のテストで成功。 |
| 追加確認：共有ノート | `list_note_members`、`get_shared_note_thumbnail`、`download_note_snapshot`（`protocol_version="0.4.0"`）、`list_share_note_commands` は成功。`list_note_snapshot_history`、`list_note_command_logs`、`download_note_command_logs` は 403。別サービスのコマンド取得とコア API のログ取得は別です。 |
| 追加確認：資料 | 資料箱の資料で `get_document_path`、タイムラインの資料で `download_document` と `get_document_thumbnail` が成功。試した対象では `download_document_latest_edit` と `list_share_document_commands` は 403、`get_document_layer`（両レイヤー）と `get_document_annotation_thumbnail` は 404。 |
| 生徒セッションで拒否 | `list_user_groups`、`get_user_group_code`、`list_subject_courses`、`list_send_reservations`、`list_trashed_shared_notes`、授業資料箱の `list_trashed_material_folders` と `list_trashed_documents` は 403。Web 版でも予約送信画面と授業資料箱のごみ箱取得が 403。 |
| 対象なし・未実行 | `get_user_group_by_code` はコードなし、`get_screen_sharing_readiness` は配信なし、`get_note_group` と `list_note_group_notes` は対象グループなし。ID 指定のノート／資料スナップショット・関連サムネイルは対象 ID を確認できず、`get_attendance_cover` は出席カードなし、`connect_share` は本人専用の共有ルームが確認できず未実行。 |
| 今回の対象外 | 提出関連 API（`list_submissions` の読み取りのみ今回より前に確認）、送信、共有設定変更、画面共有、授業参加、アカウント変更、上記以外の書き込み。 |

## カード編集と CLI の検証

生徒アカウントの自主学習ノートで確認しました（2025年12月）。

| 対象 | 確認内容 |
| --- | --- |
| `cards.edit(text=...)` | 太字つき本文を実機ノートで作成し、SDK で本文を差し替えて保存。Web クライアントで開き直し、残った範囲の太字が保持されていることを目視で確認。書式範囲の計算は Web クライアントの実装と400ケースで一致（オフライン比較）。Cookie 認証（`from_cookies`）でもエディター識別情報が導出され、書き込みが成功。 |
| CLI `lnpy` | `courses`、`assignments --unsubmitted`、`search`、`notes` を実アカウントで実行し、`--json` 出力を確認。 |

## Markdown 連携とノート作成の検証

| 対象 | 確認内容 |
| --- | --- |
| `cards.add_markdown` | 見出し・段落・箇条書き・`**太字**`（絵文字を含むUTF-16位置を含む）を自主学習ノートに書き込み、Web クライアントで太字が正しい位置に表示されることを目視確認。`note_to_markdown` でのラウンドトリップ（太字の復元）も実機で確認。 |
| `notes.create` | 空ノートを作成し、Web クライアントで正常に開くことを確認。`metadata.created_by` とヘッダの `updater` が無いアーカイブは「Failed to open Note」になることを突き止め、両方を含めるようにした。 |

## 読み取り API の再検証

- 公開 Web バンドルの `getCoursesAttributes` は `GET /api/courses/attributes?ids=…` を定義していますが、調べた画面ではこのメソッドの通信は発生しませんでした。実サービスでは、アクセス可能な授業 ID の JSON 配列を 1 つの `ids` 値として渡すと 200（`status` に2件、`invalid_ids` は空）、スカラーとカンマ区切りは 400。SDK では `client.courses.attributes(ids=[course_id, another_course_id])` に ID のリストを渡します。
- Web のノート一覧が使うサムネイルレベルは `small` と `medium`。素材のページ別メタデータのインデックスは 0 始まりです。ルート変更は不要でした。
- 資料箱の資料とタイムラインの資料は、同じ ID の型でも応答が異なりました。試した資料箱の資料はパスが 200、本体が 400、試したタイムラインの資料は本体とサムネイルが 200、パスが 400。Web バンドルにも同じパスがあるため、これらのエラーをラッパーで変換していません。検証したメソッドと未確認条件は [実アカウント検証](#実アカウント検証) を参照してください。
