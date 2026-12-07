# サンプル

リポジトリのルートで `python -m pip install .` を実行してから、以下を試してください。

| ファイル | 用途 |
| --- | --- |
| [list_courses.py](list_courses.py) | 自分の授業一覧を表示（読み取りのみ、認証が必要） |
| [render_note.py](render_note.py) | 保存済み `.lnnote` を PNG に描画（オフライン） |

```sh
python examples/list_courses.py
python examples/render_note.py note.lnnote note.png
```

授業一覧はローカルの `LOILO_COOKIE` を使用します。[認証ガイド](../docs/authentication.md) を参照してください。授業名や生成画像を公開しないよう注意してください。
