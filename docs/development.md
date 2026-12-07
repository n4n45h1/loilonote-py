# 開発・テスト・リリース

## 開発と疎通確認

```sh
python -m pip install '.[dev]'
python -m pytest
python -m ruff check .
python -m ruff format --check .
# 環境変数 LOILO_AUTH_TOKEN または LOILO_COOKIE を利用:
python -m scripts.smoke_read
# またはログイン済みのローカル Chrome を利用:
python -m scripts.smoke_read --cdp http://127.0.0.1:9222
```

スモークテストは読み取りリクエストのみを送り、クラス名・ノート名などの個人情報は出力しません。

## パッケージビルド

```sh
python -m pip install '.[dev]'
python -m build
python -m twine check --strict dist/*
```

## リリース

`v*` タグを push すると、チェック通過後に GitHub Release にソース配布物と wheel が添付されます。
タグは wheel のバージョンと一致させてください（例: バージョン `0.1.0` なら `v0.1.0`）。一致しない場合は Release を作成しません。
PyPI への公開は行いません。

ワークフローは [ci.yml](../.github/workflows/ci.yml) を参照してください。

## パッケージ構成

- `loilonote/client.py`: クライアントと認証済みリソースの初期化。
- `loilonote/resources/`: 公開オブジェクトと機能別の API。
- `loilonote/_internal/`: HTTP、補助サービス、通信プロトコル、レスポンススキーマ。
- `loilonote/_formats/`: ノート・カード・手書き形式の解析と編集。
- `loilonote/rendering/`: オフラインの描画。
- `loilonote/models.py` / `exceptions.py`: 共通の値と例外。

内部仕様は [ファイル形式](file-formats.md) と [ノート保存プロトコル](protocol.md)、検証範囲は [動作確認状況](verification.md) を参照してください。
