# LoiLoNote-py

ロイロノート・スクールの非公式 Python SDK。授業、ノート、カード、資料箱、提出箱などを一つのクライアントから操作できます。

Python 3.10 以上（CI: 3.10–3.13）。

## インストール

```sh
python -m pip install 'git+https://github.com/n4n45h1/loilonote-py.git'
```

リポジトリをクローンしている場合は、ルートで `python -m pip install .` でもインストールできます。

## クイックスタート

認証情報はローカルの環境変数 `LOILO_COOKIE` に設定します。[認証ガイド](docs/authentication.md) を参照してください。

```python
from loilonote import LoiLoNote

with LoiLoNote.from_cookies() as client:
    for course in client.courses.list():
        print(course.name)
        for note in course.notes.iter(max_items=10):
            print(note.name)
```

## ドキュメント

- [インストール](docs/getting-started.md)
- [認証](docs/authentication.md)
- [基本操作](docs/usage.md)
- [ノート・カード編集](docs/note-editing.md)
- [CLI (`lnpy`)](docs/cli.md)
- [MCP サーバー](docs/mcp.md)
- [画像・PDF 出力](docs/rendering.md)
- [API リファレンス](docs/api-reference.md)
- [サンプル](examples/README.md)
- [開発](docs/development.md)
- [動作確認状況](docs/verification.md)

LoiLo 社とは無関係の非公式プロジェクトです。利用を許可されたデータのみを扱ってください。非公開 API の変更やアカウントの権限によって動作が変わる場合があります。

## ライセンス

MIT License. See [LICENSE](LICENSE).
