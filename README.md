# LoiLoNote-py

ロイロノート・スクール Web 版の非公式 Python SDK です。授業・ノート・資料の取得から、個人ノートの編集、カードの描画まで Python で扱えます。

Python 3.10 以上対応（CI: 3.10–3.13）。

## クイックスタート

リポジトリを取得済みの環境で、ルートから実行してください。

```sh
python -m pip install .
```

認証済みの自分のセッションを環境変数 `LOILO_COOKIE` に安全に設定した場合、次のコードで授業一覧を取得できます。

```python
from loilonote import LoiLoNote

with LoiLoNote.from_cookies() as loilo:
    for course in loilo.courses.list():
        print(course.name)
        for note in course.notes.iter(max_items=10):
            print(note.name)
```

Google / Microsoft ログイン済みの Chrome を利用する方法もあります。認証情報の取り扱いと設定手順は [認証ガイド](docs/authentication.md) を参照してください。

## 主な機能

| 機能 | 内容 |
| --- | --- |
| 授業・ノート | 一覧、詳細、ダウンロード、履歴 |
| 資料・提出 | 資料箱、添付、タイムライン、提出箱 |
| カード操作 | テキスト、写真、手書き、連結、入れ子、複製 |
| 描画・出力 | カード画像、ノート画像、PDF、元の素材 |
| リアルタイム | 検索、通知、共同編集接続（検証範囲に制限あり） |

すべての操作が実アカウントで検証済みというわけではありません。[対応状況](docs/compatibility.md) を確認してください。

## ドキュメント

- [インストール・依存関係](docs/getting-started.md)
- [認証ガイド](docs/authentication.md)
- [高水準 SDK（v0.2）](docs/high-level.md)
- [基本的な使い方](docs/usage.md)
- [API リファレンス](docs/api-reference.md)
- [ノート・カード編集](docs/note-editing.md)
- [描画・画像・PDF 出力](docs/rendering.md)
- [ファイル形式](docs/file-formats.md)
- [実アカウント検証・対応状況](docs/compatibility.md)
- [開発・テスト・リリース](docs/development.md)
- [実行できるサンプル](examples/README.md)

## 注意事項

LoiLo 社とは無関係の非公式プロジェクトです。非公開 Web API の変更により動作しなくなる可能性があります。自分が操作を許可されたデータにのみ使用し、認証情報や授業データを公開しないでください。書き込み操作は実際のサーバーデータを変更します。
