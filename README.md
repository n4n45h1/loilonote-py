# loilonote-py

ロイロノート・スクール Web 版の非公式 Python クライアントです。Python 3.10 以上に対応します。LoiLo 社とは無関係で、Web API の変更により動かなくなる可能性があります。

## インストール

```sh
python -m pip install .
# ログイン済み Chrome に接続する場合
python -m pip install '.[browser]'
# 検索、通知 WebSocket、共同編集 Socket.IO を使う場合
python -m pip install '.[realtime]'
```

## Google または Microsoft でログインする学校

1. Chrome をローカルの DevTools ポート付きで起動します。ポートを外部に公開しないでください。既にポート付きで起動している場合は、その Chrome を使います。
2. Chrome で [ロイロノート](https://loilonote.app/) を開き、自分で Google/Microsoft にサインインし、授業一覧を開きます。Google/Microsoft のパスワードをこのライブラリへ渡す必要はありません。
3. ライブラリを実行します。Chrome の再起動やログアウト、操作中のタブのリロードは行いません。

```sh
google-chrome --user-data-dir="$(mktemp -d)" --remote-debugging-address=127.0.0.1 --remote-debugging-port=9222 https://loilonote.app/
```

このコマンドで作る Chrome プロファイルはブラウザのセッションを保持します。使い終えたら、その Chrome を閉じてプロファイルを削除してください。ライブラリ自体はトークンや cookie をファイルに書き込みません。

```python
from loilonote import LoiLoNote

with LoiLoNote.from_browser("http://127.0.0.1:9222") as loilo:
    groups = loilo.list_courses()
    course = next(
        (course for group in groups for course in group.get("courses", [])), None
    )
    if course:
        notes = loilo.list_notes(course_id=course["course_id"], limit=20)
        for note in notes.get("notes", []):
            print(note["name"])
```

## トークン・Cookie、またはロイロの学校 ID でログイン

```python
import os

from loilonote import LoiLoNote, Session

# LOILO_AUTH_TOKEN または LOILO_COOKIE（Cookie ヘッダー形式）を環境変数で渡す。
with LoiLoNote(
    Session(
        auth_token=os.getenv("LOILO_AUTH_TOKEN"),
        cookie=os.getenv("LOILO_COOKIE"),
    )
) as loilo:
    groups = loilo.list_courses()
```

Cookie のみの場合はロイロの初期状態から API トークンを取得します。トークンのみでは Web 同一オリジンの一部 API に必要な Cookie や、補助サービスの接続先がありません。補助接続先を明示する場合は `Session(app_endpoints=...)`、またはログイン済み Chrome を使ってください。401 の場合はブラウザで再認証して新しいクライアントを作ってください。

SSO ではないロイロ専用の学校 ID を使う場合は `LoiLoNote.from_native_login(school_id, user_id, password)` も利用できます。ネイティブログインはモックで検証済み、実アカウントでは未検証です。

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

個別メソッドと入力フィールドは [エンドポイント定義](loilonote/_operations.py) または `help(loilo.list_notes)` を参照してください。パスの ID は位置引数またはキーワード引数、クエリやボディはキーワード引数です。バイナリ入力には `Upload(filename, content, content_type)` または `bytes`、ダウンロードには `bytes`（一部でリビジョン付き `Download`）を使います。既知のレスポンスには型を付け、その他は JSON をそのまま返します。ページングは応答に `next_page_key` があれば、次の呼び出しで同じ引数名で渡します。

**実アカウントで検証した範囲:** Google ログイン済み Chrome の認証情報取得、授業の一覧・詳細・終了年度、個人・共有ノート一覧、ノートの HEAD、タイムライン、提出箱一覧（`limit` 省略）、資料箱一覧・フォルダ内容、検索用アプリトークン交換です。グループ一覧はこのアカウントで 403 でした。**書き込み、他の読み取り API、リアルタイム通信は実アカウント未検証です。** 書き込みメソッドはサーバーのデータを変更します。自分が操作を許可されたデータにだけ利用してください。

`APIError` には `status_code` があり、401/403/429 はそれぞれ専用の例外になります。通信失敗は `TransportError`、認証や応答形式の問題は `AuthenticationError`、`ProtocolError` です。エラー本文、資格情報、トークン付き URL は例外に含めません。資格情報をソースコード、ログ、コミットに残さないでください。

## 開発と疎通確認

```sh
python -m pip install '.[dev]'
python -m pytest
ruff check .
# 環境変数 LOILO_AUTH_TOKEN または LOILO_COOKIE を利用:
python -m scripts.smoke_read
# またはログイン済みのローカル Chrome を利用:
python -m scripts.smoke_read --cdp http://127.0.0.1:9222
```

スモークテストは読み取りリクエストのみを送り、クラス名・ノート名などの個人情報は出力しません。
