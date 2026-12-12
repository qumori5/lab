# lab

いろいろ試すためのリポジトリ。育ったものは別のリポジトリに独立させる。

## 構成

- `apps/<名前>/` : アプリ (`apps/tt` 作業ログ、`apps/diary` 日記。どちらもデータは Dropbox)
- `analysis/<テーマ>/` : データ分析
- `sandbox/` : 気軽なお試し

## ルール

- 1テーマ = 1フォルダ。他のテーマのファイルは参照しない
- commit はなるべくテーマごとに分け、`テーマ名: 内容` の形で書く
- パスワード、API キー、個人情報、大きなデータは commit しない

## 独立させる手順

```sh
git subtree split --prefix=analysis/<テーマ> -b split-<テーマ>
gh repo create qumori5/<テーマ> --private
git push https://github.com/qumori5/<テーマ>.git split-<テーマ>:main
```
