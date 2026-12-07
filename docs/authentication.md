# 認証ガイド

| 方法 | 利用条件 |
| --- | --- |
| `LoiLoNote.from_cookies()` | 自分のロイロセッション。Chrome 連携不要 |
| `LoiLoNote.from_browser()` | ローカルのログイン済み Chrome と `browser` extra |
| `LoiLoNote(Session(...))` | 既存のトークン・Cookie を指定する場合 |
| `LoiLoNote.from_native_login()` | 学校 ID 認証。実アカウントでの成功は未検証 |

認証情報はローカルで管理し、AI や外部サービス、リポジトリには送らないでください。

## Google または Microsoft でログインする

1. Chrome をローカルの DevTools ポート付きで起動します。ポートを外部に公開しないでください。既にポート付きで起動している場合は、その Chrome を使います。
2. Chrome で [ロイロノート](https://loilonote.app/) を開き、自分で Google/Microsoft にサインインし、授業一覧を開きます。Google/Microsoft のパスワードをこのライブラリへ渡す必要はありません。
3. ライブラリを実行します。Chrome の再起動やログアウト、操作中のタブのリロードは行いません。

```sh
google-chrome --user-data-dir="$(mktemp -d)" --remote-debugging-address=127.0.0.1 --remote-debugging-port=9222 https://loilonote.app/
```

このコマンドで作る Chrome プロファイルはブラウザのセッションを保持します。使い終えたら、その Chrome を閉じてプロファイルを削除してください。ライブラリ自体はトークンや cookie をファイルに書き込みません。

```python
from loilonote import LoiLoNote

with LoiLoNote.from_browser("http://127.0.0.1:9222") as client:
    for course in client.courses.list():
        print(course.name)
        for note in course.notes.iter(max_items=20):
            print(note.name)
```

## トークン・Cookie、またはロイロの学校 ID でログイン

Google / Microsoft でロイロにログイン済みで、Playwright やリモートデバッグを使わない場合は、本人のロイロ用 `connect.sid` Cookie を渡せます。

1. 普段のブラウザで [ロイロノート](https://loilonote.app/) にログインして授業一覧を開きます。
2. Chrome の DevTools で **Application → Storage → Cookies → https://loilonote.app** を開き、`connect.sid` の値だけを確認します。Google / Microsoft 側の Cookie は不要です。
3. 自分の端末内で `LoiLoNote.from_cookies({"connect.sid": value})` に渡します。Cookie ヘッダーの文字列、または引数なしで環境変数 `LOILO_COOKIE`（`connect.sid=値` の形式）も使えます。Cookie はパスワードと同様に扱い、ソースコード、チャット、ログ、シェル履歴には残さないでください。

```python
from loilonote import LoiLoNote

# LOILO_COOKIE は自分の端末で安全に設定する。
with LoiLoNote.from_cookies() as client:
    courses = client.courses.list()
```

手元にエクスポート済みのデータがある場合は、Chrome の **Copy as cURL (bash)**（`https://loilonote.app` 宛てで、`-H 'cookie: …'` または `-b '…'` を含むもの）、Cookie-Editor 形式の JSON 配列（文字列またはデコード済みの配列）、Netscape `cookies.txt` の**内容**も渡せます。cURL は実行せず、ファイル名を渡してもライブラリはファイルを読みません。JSON と Netscape では `loilonote.app` / `.loilonote.app` のルートパスにある `connect.sid` だけを取り込みます。エクスポートは他の認証情報を含む場合があるため、可能なら Cookie 1 つを渡す方法を使ってください。

実アカウントでは、Google ログイン済み Chrome にあった loilonote.app の Cookie は `connect.sid` の 1 つだけでした（`HttpOnly`・`Secure`、ログインから約 30 日で期限切れ）。`connect.sid` だけを Cookie ヘッダー・cURL・JSON・Netscape の各形式で渡し、ブラウザを使わずに `client.courses.list()` が成功することを確認しています。期限が切れたら、ブラウザでログインし直して取り直してください。

最初のコア API 呼び出し時にロイロから API トークンを取得し、メモリ内に保持します。ロイロがログイン画面に戻す場合は `SessionExpiredError` になります。API トークンの期限や自動更新は未確認です。認証が切れたらブラウザで再ログインし、現在の Cookie を渡してクライアントを作り直してください。

API トークンや Cookie ヘッダーを直接指定するには `Session` を使います。

```python
import os

from loilonote import LoiLoNote, Session

# LOILO_AUTH_TOKEN または LOILO_COOKIE（Cookie ヘッダー形式）を環境変数で渡す。
with LoiLoNote(
    Session(
        auth_token=os.getenv("LOILO_AUTH_TOKEN"),
        cookie=os.getenv("LOILO_COOKIE"),
    )
) as client:
    courses = client.courses.list()
```

Cookie のみの場合はロイロの初期状態から API トークンを取得します。トークンのみでは Web 同一オリジンの一部 API に必要な Cookie や、補助サービスの接続先がありません。補助接続先を明示する場合は `Session(app_endpoints=...)`、またはログイン済み Chrome を使ってください。401 の場合はブラウザで再認証して新しいクライアントを作ってください。

SSO ではないロイロ専用の学校 ID を使う場合は `LoiLoNote.from_native_login(school_id, user_id, password)` も利用できます。実サービスではダミー情報が `AuthenticationError` になることを確認しました。有効な学校 ID でのログイン成功はモックのみです。

## 編集者の設定

編集する場合は `Editor(user_id, display_name, device_id)` を作成し、クライアント生成時に `editor=editor` として渡します。本人の情報だけを指定してください。読み取りだけなら不要です。[ノート・カード編集](note-editing.md) を参照してください。
