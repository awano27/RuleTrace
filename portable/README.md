# 単体 HTML 版の開発

配布用の [RuleTrace.html](../RuleTrace.html) は、Edge または Chrome で単独で開けます。ローカル HTML、JavaScript、Web Workers、WebAssembly を利用できる環境が対象です。制限がある場合は [日本語](../RuleTrace-Copilot.txt) または [英語](../RuleTrace-Copilot.en.txt) のテキスト手順をご利用ください。

## ビルドとテスト

開発環境は Python 3.11 以上です。プロジェクトのルートで実行します。

```sh
python -m pip install ".[test]"
python -m playwright install chromium
python -B portable/build.py
python -B -m unittest discover -s tests
python -B tests/portable.py --browser chromium
python -B tests/extended.py --browser chromium
python -B tests/browser.py
python -B tests/stdio.py
```

Edge と Chrome が既にある場合は追加で確認できます。

```sh
python -B tests/portable.py --browser msedge chrome
python -B tests/extended.py --browser msedge
python -B tests/extended.py --browser chrome
```

- `portable/build.py` は同梱した依存ファイルのハッシュを確認し、HTML に UI、見本、SQLite、ライセンスを埋め込みます。ビルドそのものはネットワークを使いません。
- [自動テスト](../.github/workflows/test.yml) は単体 HTML を再生成して差分を確認します。単体版の操作テストはブラウザーをオフラインにし、クリップボードをテスト用に置き換えます。社内アカウントは使いません。
- `python -B portable/package.py output/distribution` は HTML を再生成し、日英の手順書付き ZIP と社内確認キットを作ります。同名の ZIP がある場合は別の出力先を指定してください。配布時は [日](company-check.ja.txt)・[英](company-check.en.txt) の手順と同じ内容を使います。

## データと実行の境界

- [会議の抽出条件](../ruletrace/samples/meeting-patterns.json) は両版で共通です。抽出した条件は利用者が確認します。会議の原文は Copilot の依頼文とテスト JSON から除きます。社内確認キットは固定の架空例だけを依頼文に使います。
- 単体版はタブ内のメモリと利用者が保存したファイルだけを使います。実行ごとに新しい Worker を作り、例ごとにメモリ上の SQLite を開きます。入力は値として登録し、`query_only` を有効にして SELECT を実行します。5秒を超えるとページ側から Worker を終了します。
- 標準例は注文・決済の1対1の等値 INNER JOIN または予約の CASE を扱います。`amount`、`order_amount`、`minutes_left` の [境界条件と件数上限](../ruletrace/samples/boundaries.json) は両版で共通です。非負の整数の比較、BETWEEN、IN、単純 CASE、定数の加減算などから最初の4つの異なる境界値と前後を試します。生成値は0から1兆の範囲です。期待値は規則から独立に計算します。数式によっては検出されません。
- 手元の SQL が見本と同じ意味か、実際のデータベースの設定で同じ結果になるかは、別途確認してください。

## カスタムルールの形式

`ruletrace-offline-3` は `format`、`name`、`spec` を持ち、任意で `sql` を含みます。読み込み時には SQL を自動実行しません。ブラウザーと Python の設定は [custom.json](../ruletrace/samples/custom.json) を参照してください。

| 種類 | 入力と期待値 | 見本 |
| --- | --- | --- |
| `threshold` | ID は TEXT、入力・出力と基準値は整数。比較と2つの結果から直前・同値・直後を作り、追加の整数を24件まで指定できます | [送料](../examples/shipping.json) · [SQL](../examples/shipping.sql) |
| `cases` | 表ごとの `columns` と、各例の `rows` と `expected` を記述します。空の表は `[]`。行の順序は無視し、重複数と値を比較します | [会員特典](../examples/member.json) · [SQL](../examples/member.sql) |

`cases` は最大24例、4表、各12列、1例あたり各表20行、出力80行です。表と列には重複しない英数字と `_` を使い、英字か `_` で始めます。63文字以内で予約語は使えません。型は TEXT、INTEGER、REAL です。文字列は256文字以内、数値は絶対値が1兆以内です。`null` も指定できます。JSON は空白を除く UTF-8 表現で160,000バイトまで、ファイル全体で300,000バイトまでです。SQL は6,000文字以内です。

簡単な `CREATE TABLE` の取り込みは、列名と型から見本を作る補助です。VARCHAR は TEXT、INT は INTEGER、FLOAT は REAL にまとめます。制約・既定値・索引は検証しません。実際の DDL は実行しません。

カスタム SQL では、定義した列を指定した順序と名前で返します。必要に応じて `AS` を付けます。読み取り専用の SELECT、JOIN、LEFT JOIN、CASE、GROUP BY、COUNT や SUM など一部の関数に対応します。コメント、更新、複数文、サブクエリ、WITH や UNION は使えません。結果の大小や型の扱いは SQLite に従います。

## 互換性

- 既存の注文・予約の保存形式は `ruletrace-offline-1`、保存した境界例を含む場合は `ruletrace-offline-2` です。項目と値の組を24件まで記録します。いずれも再読み込みできます。
- カスタムルールの JSON は `python -m ruletrace custom テスト.json --sql query.sql` でも実行できます。SQL は明示的に指定したファイルから読みます。
- [Python 版](../docs/python.md) のレビュー用 `*.draft.json`、承認済み `*.rule.json` は別形式です。ブラウザーでの一致や社内確認キットの自己申告は承認になりません。

## 同梱ライブラリ

[sql.js](https://github.com/sql-js/sql.js) 1.17.0 の `dist/sql-wasm-inline.js` を [npm 配布物](https://registry.npmjs.org/sql.js/-/sql.js-1.17.0.tgz) から取得し、[MIT ライセンス](vendor/sql.js/LICENSE) とともに同梱しています。
