# インストール

リポジトリのルートで `python -m pip install .` を実行すると基本機能を利用できます。追加機能は必要なものだけインストールしてください。

| 用途 | コマンド |
| --- | --- |
| 基本 SDK | `python -m pip install .` |
| Chrome 連携 | `python -m pip install '.[browser]'` |
| 検索・通知・共同編集接続 | `python -m pip install '.[realtime]'` |
| 両方 | `python -m pip install '.[browser,realtime]'` |
| 開発 | `python -m pip install '.[dev]'` |

## 詳細

Python 3.10 以上が必要です。GitHub Actions では 3.10〜3.13 をテストします。
以下は互換性のために残している requirements ファイルを使う方法です。オプション機能のインストール方法も併記しています。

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

次は [認証ガイド](authentication.md) を参照してください。
