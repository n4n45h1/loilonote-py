# loilonote-py

ロイロノート・スクール Web 版の非公式 Python クライアントです。Python 3.10 以上に対応します。LoiLo 社とは無関係で、Web API の変更により動かなくなる可能性があります。

## インストール

Python 3.10 以上が必要です。GitHub Actions では 3.10〜3.13 をテストします。
以下はリポジトリのルートから実行してください。

```sh
python -m pip install -r requirements.txt
# ログイン済み Chrome に接続する場合
python -m pip install '.[browser]'
# 検索、通知 WebSocket、共同編集 Socket.IO を使う場合
python -m pip install '.[realtime]'
# テスト・整形チェック・パッケージの検証をする場合
python -m pip install -r requirements-dev.txt
```

依存関係は `pyproject.toml` で管理し、requirements ファイルは同じ定義を参照します。
通常のインストールには HTTP 通信用の httpx と、描画・画像処理用の Pillow が含まれます。
Playwright とリアルタイム通信用の依存関係は、対応する機能を使わなければ不要です。

`v*` タグを push すると、チェック通過後に GitHub Release にソース配布物と wheel が添付されます。
タグは wheel のバージョンと一致させてください（例: バージョン `0.1.0` なら `v0.1.0`）。一致しない場合は Release を作成しません。
PyPI への公開は行いません。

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

Google / Microsoft でロイロにログイン済みで、Playwright やリモートデバッグを使わない場合は、本人のロイロ用 `connect.sid` Cookie を渡せます。

1. 普段のブラウザで [ロイロノート](https://loilonote.app/) にログインして授業一覧を開きます。
2. Chrome の DevTools で **Application → Storage → Cookies → https://loilonote.app** を開き、`connect.sid` の値だけを確認します。Google / Microsoft 側の Cookie は不要です。
3. 自分の端末内で `LoiLoNote.from_cookies({"connect.sid": value})` に渡します。Cookie ヘッダーの文字列、または引数なしで環境変数 `LOILO_COOKIE`（`connect.sid=値` の形式）も使えます。Cookie はパスワードと同様に扱い、ソースコード、チャット、ログ、シェル履歴には残さないでください。

```python
from loilonote import LoiLoNote

# LOILO_COOKIE は自分の端末で安全に設定する。
with LoiLoNote.from_cookies() as loilo:
    courses = loilo.list_courses()
```

手元にエクスポート済みのデータがある場合は、Chrome の **Copy as cURL (bash)**（`https://loilonote.app` 宛てで、`-H 'cookie: …'` または `-b '…'` を含むもの）、Cookie-Editor 形式の JSON 配列（文字列またはデコード済みの配列）、Netscape `cookies.txt` の**内容**も渡せます。cURL は実行せず、ファイル名を渡してもライブラリはファイルを読みません。JSON と Netscape では `loilonote.app` / `.loilonote.app` のルートパスにある `connect.sid` だけを取り込みます。エクスポートは他の認証情報を含む場合があるため、可能なら Cookie 1 つを渡す方法を使ってください。

実アカウントでは、Google ログイン済み Chrome にあった loilonote.app の Cookie は `connect.sid` の 1 つだけでした（`HttpOnly`・`Secure`、ログインから約 30 日で期限切れ）。`connect.sid` だけを Cookie ヘッダー・cURL・JSON・Netscape の各形式で渡し、ブラウザを使わずに `list_courses` が成功することを確認しています。期限が切れたら、ブラウザでログインし直して取り直してください。

最初のコア API 呼び出し時にロイロから API トークンを取得し、メモリ内に保持します。ロイロがログイン画面に戻す場合は `SessionExpiredError` になります。API トークンの期限や自動更新は未確認です。認証が切れたらブラウザで再ログインし、現在の Cookie を渡してクライアントを作り直してください。

API トークンを直接渡す場合や、従来の `Session` を使う場合は以下の形式も使えます。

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

SSO ではないロイロ専用の学校 ID を使う場合は `LoiLoNote.from_native_login(school_id, user_id, password)` も利用できます。実サービスではダミー情報が `AuthenticationError` になることを確認しました。有効な学校 ID でのログイン成功はモックのみです。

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

書き込みメソッドはサーバーのデータを変更します。自分が操作を許可されたデータにだけ利用してください。

個人ノートのカードの追加・連結・複製・削除・入れ子、背景色・移動・手書き、添付素材の取得には、[ノート形式と編集ヘルパ](RECON.md) を参照してください。ノートの ZIP 書き出しと、Web 版のカード PDF／画像書き出しは別機能です。

JPEG／PNG からの写真カード、既存カードへの録音データ追加、本人の既存テストのカード化には、[写真・録音・テストのヘルパ](RECON.md#写真録音テスト) を使えます。

`APIError` には `status_code` があり、401/403/429 はそれぞれ専用の例外になります。通信失敗は `TransportError`、認証や応答形式の問題は `AuthenticationError`、`ProtocolError` です。エラー本文、資格情報、トークン付き URL は例外に含めません。資格情報をソースコード、ログ、コミットに残さないでください。

## Python でカードとノートを描画

```python
from pathlib import Path

from loilonote import render_card, render_note, render_note_pdf

archive = Path("note.lnnote").read_bytes()
render_card(archive, card_id).save("card.png")
render_note(archive).save("desk.png")
Path("cards.pdf").write_bytes(render_note_pdf(archive))
```

Chrome は不要です。ダウンロード済みの素材は各関数に `assets={asset_id: bytes}` で渡せます。画像と手書きには素材本体、PDF やファイルカードには描画したいページの画像を渡してください。素材をロイロから取得する場合は、認証済みの `client=loilo` を渡せます。描画処理はノートを書き換えません。

背景色・テキストのサイズ、色、配置・手書き（鉛筆、ペン、ブラシ）・写真の EXIF 向き補正に対応します。机上ではカードの配置、入れ子、連結線を描きます。取得できない写真・サムネイル、テスト、地図などは簡易ラベルで代替します。シンキングツールも利用可能なサムネイルがあれば表示します。

日本語フォントは同梱しません。システムの日本語フォントを検出できない場合や書体を選びたい場合は `font_path="/path/to/font.ttc"` を指定してください。文字組みや線の描画は Web 版と完全には一致しません。PDF は既定で最上位カードごとに一枚の画像ページを作ります。`card_ids=[card_id]` でページを選べます。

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
