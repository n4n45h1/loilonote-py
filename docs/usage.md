# 基本的な使い方

[インストール](getting-started.md) と [認証](authentication.md) を済ませてください。まずは読み取り操作から試してください。

## 対応機能

| 機能 | メソッド例 |
| --- | --- |
| 授業・グループ | `list_courses`, `get_course`, `list_closed_courses` |
| 個人／共有ノート、履歴、フォルダ | `list_notes`, `list_shared_notes`, `download_note`, `list_note_snapshot_history` |
| 資料箱・添付 | `get_material_folder`, `download_document`, `download_asset` |
| タイムライン・送信 | `list_timeline`, `list_send_reservations`, `send_document` |
| 提出箱・提出 | `list_submissions`, `list_submission_answers`, `submit_document` |
| 画面共有・通知 | `get_screen_sharing_state`, `list_mobile_pushes`, `connect_notifications` |
| 検索・共同編集・小テスト・出席 | `search_notes`, `search_materials`, `connect_share`, `get_quiz_cover`, `get_attendance_cover` |

個別メソッドと入力フィールドは [API リファレンス](api-reference.md)（[エンドポイント定義](../loilonote/_operations.py)） または `help(loilo.list_notes)` を参照してください。パスの ID は位置引数またはキーワード引数、クエリやボディはキーワード引数です。バイナリ入力には `Upload(filename, content, content_type)` または `bytes`、ダウンロードには `bytes`（一部でリビジョン付き `Download`）を使います。既知のレスポンスには型を付け、その他は JSON をそのまま返します。ページングは応答に `next_page_key` があれば、次の呼び出しで同じ引数名で渡します。

書き込みメソッドはサーバーのデータを変更します。自分が操作を許可されたデータにだけ利用してください。

個人ノートのカードの追加・連結・複製・削除・入れ子、背景色・移動・手書き、添付素材の取得には、[ノート編集](note-editing.md) と [ファイル形式](file-formats.md) を参照してください。ノートの ZIP 書き出しと、Web 版のカード PDF／画像書き出しは別機能です。

JPEG／PNG からの写真カード、既存カードへの録音データ追加、本人の既存テストのカード化には、[写真・録音・テストのヘルパ](note-editing.md#写真録音テスト) を使えます。

`APIError` には `status_code` があり、401/403/429 はそれぞれ専用の例外になります。通信失敗は `TransportError`、認証や応答形式の問題は `AuthenticationError`、`ProtocolError` です。エラー本文、資格情報、トークン付き URL は例外に含めません。資格情報をソースコード、ログ、コミットに残さないでください。
