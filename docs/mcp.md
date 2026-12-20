# MCP サーバー (`lnpy-mcp`)

MCP (Model Context Protocol) サーバーで、Claude・Codex・OpenCode などの AI エージェントから SDK を直接呼べます。CLI と同じく公開 SDK の上に乗っており、独自の通信実装はありません。

## インストール

```sh
python -m pip install .[mcp]
```

## 起動

stdio サーバーなので、各エージェントの MCP 設定に登録して使います。認証は `LOILO_COOKIE`（[認証ガイド](authentication.md)）。

```sh
lnpy-mcp                # 読み取りツールのみ
lnpy-mcp --allow-write  # ノートを変更するツールも登録
```

`LOILO_ALLOW_WRITE=1` でも書き込みツールを有効にできます。

Claude Code (`.mcp.json`) の例:

```json
{
  "mcpServers": {
    "loilonote": {
      "command": "lnpy-mcp"
    }
  }
}
```

クッキーは設定ファイルに書かず、サーバーを起動する環境の `LOILO_COOKIE` 環境変数で渡してください。`.mcp.json` はリポジトリにコミットされることが多く、認証情報を書くと閲覧者全員にセッションを渡すことになります。

## ツール一覧

読み取り（常に登録）:

| ツール | 内容 |
|---|---|
| `list_courses` | 授業一覧（終了済み年度も含む） |
| `list_notes` | ノート一覧 |
| `list_assignments` | 全授業の提出箱一覧（`unsubmitted` で未提出のみ） |
| `search_notes` | ノート全文検索 |
| `list_cards` | ノートのカード一覧（0 始まりインデックス付き） |
| `inspect_note` | ノートの詳細（バージョン・カード数・本文テキスト） |
| `list_timeline` | 授業のタイムライン |
| `list_materials` | 資料箱フォルダの中身 |
| `search_materials` | 資料検索 |
| `download_material` | 資料のダウンロード |
| `export_note` | ノートを pdf / png / zip で保存 |
| `get_note_markdown` | ノートをMarkdownとして出力 |

書き込み（`--allow-write` 時のみ登録）:

| ツール | 内容 |
|---|---|
| `add_text_card` | テキストカード追加 |
| `set_card_text` | 既存カード本文の書式保持置き換え |
| `delete_card` | カード削除 |
| `move_card` | カードの移動 |
| `set_card_color` | カードの背景色変更 |
| `duplicate_card` | カードの複製 |
| `connect_cards` | カード同士の連結 |
| `add_markdown` | Markdownをカード群として追加 |
| `create_note` | ノート作成（Markdown指定可） |
| `rename_note` | ノートの改名 |

## 注意

- 書き込みツールは登録自体を省略する設計です。許可していない環境では AI が呼ぼうとしてもツールが存在しません。
- 書き込みツールは保存前にノートを `~/.loilonote-py/backups/` へ自動バックアップし、結果の `backup` にパスを返します。`dry_run: true` を渡すと保存しません。
- 課題の提出・送信に相当するツールはありません。
- カード指定は `list_cards` のインデックスかカード ID です。
