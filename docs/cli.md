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

# ノートの詳細（名前・バージョン・カード数・本文テキスト）
lnpy note inspect 123456

# 資料箱
lnpy materials list <group_id>
lnpy materials download <document_id> -o file.pdf

# ノートをまとめてバックアップ（.lnnote を連続ダウンロード）
lnpy backup                 # 自主学習ノート全部
lnpy backup --course 123456 # 授業のノート全部
lnpy backup --all           # 全授業＋自主学習

# 2つの .lnnote ファイルの差分（オフライン、ネットワーク不要）
lnpy note diff old.lnnote new.lnnote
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

# カードの移動・複製（座標はカード中心）
lnpy --allow-write note move-card 123456 0 --x 400 --y 300
lnpy --allow-write note duplicate-card 123456 0 --x 800 --y 300

# カードの背景色（#AARRGGBB）
lnpy --allow-write note set-color 123456 0 "#FFFFFF00"

# カード同士の連結
lnpy --allow-write note connect 123456 0 1

# ノートの改名
lnpy --allow-write note rename 123456 "新しい名前"

# Markdown 連携
lnpy note export-md 123456                    # ノートをMarkdownで出力
lnpy note export-md 123456 -o note.md
lnpy --allow-write note import-md 123456 README.md   # Markdownをカードとして追加
lnpy --allow-write note create "新しいノート" --from README.md  # Markdownからノート作成
```

Markdown 変換では、見出し（`#`）は大きめの文字、`**太字**`は実際の太字書式、箇条書きは `•` 付きテキストになります。画像・手書き・入れ子カードはMarkdownに完全変換できないため、エクスポート時はプレースホルダ行になります。

## バックアップと dry-run

書き込みコマンドは保存前に、サーバー上のノートを自動でバックアップします。保存先は `~/.loilonote-py/backups/`（`LOILO_BACKUP_DIR` で変更可）で、`<note_id>-<タイムスタンプ>.lnnote` というファイル名です。バックアップはノート本体のみで、参照されている画像などのアセットは含みません。

`--dry-run` を付けると、変更をローカルに適用するだけでサーバーには保存しません（バックアップは取られます）。

```sh
lnpy --allow-write --dry-run note set-text 123456 0 "試し"
```

## 注意

- `set-text` は差分編集です。変更のない部分の書式（太字・色・行間）は保持されます。
- 課題の提出・送信に相当する操作は CLI にはありません。
- 授業内ノートには `--course <course_id>` を指定してください（省略時は自主学習）。
