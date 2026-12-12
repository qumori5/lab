# jn

日記ツール (a-Shell / iPhone 向け)。標準ライブラリのみ・1ファイル。

```sh
jn                    # 直近3日分の内容を表示
jn add 今日は晴れ     # 今日の日記に「HH:MM 文章」を追記
jn list               # 一覧
jn search 単語        # 検索
jn show [日付]        # 表示
```

## 起動

PATH の通った場所にリンクを張ると、`jn` だけで起動できる。

```sh
ln -s "$PWD/jn" ~/.local/bin/jn     # or anywhere on PATH
```

a-Shell で PATH を使わない場合は `python jn/jn add 文章`。

## 設定

- 保存先 (既定): `~/Dropbox/codes/jn/YYYY-MM-DD.md`
- 変更: `~/.jnrc` か `~/Documents/.jnrc` (a-Shell は後者) に `dir = パス`、または環境変数 `JN_DIR`
- 旧 `diary.py` の `~/.diaryrc` / `DIARY_DIR` は読まないので、使っていたら改名する
