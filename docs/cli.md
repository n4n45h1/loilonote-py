# CLI (`lnpy`)

`lnpy` は SDK の上に乗ったコマンドラインインターフェースです。人間が対話的に使うほか、`--json` でスクリプトや AI エージェントからの利用を想定しています。

## 認証

[認証ガイド](authentication.md) と同じく `connect.sid` クッキーを使います。`LOILO_COOKIE` 環境変数に設定してください。コマンド引数では受け付けません（プロセス一覧に認証情報が残るため）。

```sh
export LOILO_COOKIE="connect.sid=..."
```

## 読み取りコマンド

```sh
# 授業一覧（終了済み年度も含む）
lnpy courses
lnpy courses --json

# 自主学習ノートの一覧（--course で授業を指定可能）
lnpy notes
lnpy notes --course 123456

# 提出箱の一覧（全授業を走査）
lnpy assignments
lnpy assignments --unsubmitted

# ノート全文検索
lnpy search "期末テスト"

# ノート内のカード一覧
lnpy note show 123456

# エクスポート（pdf / png / zip）
lnpy export 123456 --format pdf
lnpy export 123456 --format png -o note.png --fetch-assets
lnpy export 123456 --format zip
```

全コマンドに `--json` を付けると機械可読な JSON を標準出力に出します。

## 書き込みコマンド

ノートを変更するコマンドは、明示的に `--allow-write` を付けた場合だけ実行されます。

```sh
# テキストカードの追加
lnpy --allow-write note add-text 123456 "メモ"

# 既存カードの本文を書式を保って置き換え
# カードは `note show` の 0 始まりのインデックスかカード ID で指定
lnpy --allow-write note set-text 123456 0 "書き換え後の本文"

# カードの削除
lnpy --allow-write note delete-card 123456 0
```

書き込み前のノートは自動ではバックアップされません。必要なら先に `lnpy export <id> --format zip` で保存してください。

## 注意

- `set-text` は差分編集です。変更のない部分の書式（太字・色・行間）は保持されます。
- 課題の提出・送信に相当する操作は CLI にはありません。
- 授業内ノートには `--course <course_id>` を指定してください（省略時は自主学習）。
