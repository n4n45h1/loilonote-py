# インストール

PyPI には公開していません。GitHub から直接インストールできます。

```sh
python -m pip install 'git+https://github.com/n4n45h1/loilonote-py.git'
```

リポジトリをクローンして開発する場合は、ルートで `python -m pip install .` を実行します。追加機能は必要なものだけインストールしてください。

| 用途 | コマンド |
| --- | --- |
| 基本 SDK | `python -m pip install .` |
| Chrome 連携 | `python -m pip install '.[browser]'` |
| 検索・通知・共同編集接続 | `python -m pip install '.[realtime]'` |
| MCP サーバー (`lnpy-mcp`) | `python -m pip install '.[mcp]'` |
| すべて | `python -m pip install '.[browser,realtime,mcp]'` |
| 開発 | `python -m pip install '.[dev]'` |

基本 SDK のインストールにはコマンドライン `lnpy` が含まれます。使い方は [CLI ガイド](cli.md) を参照してください。GitHub からの直接インストールでも extras を指定できます（例: `'loilonote[browser] @ git+https://github.com/n4n45h1/loilonote-py.git'`）。

## 依存関係

Python 3.10 以上が必要です。GitHub Actions では 3.10〜3.13 をテストします。

依存関係は `pyproject.toml` で管理し、requirements ファイルは同じ定義を参照します。
通常のインストールには HTTP 通信用の httpx と、描画・画像処理用の Pillow が含まれます。
Playwright とリアルタイム通信用の依存関係は、対応する機能を使わなければ不要です。

次は [認証ガイド](authentication.md) を参照してください。
