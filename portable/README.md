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
python -B tests/receipt.py --browser chromium
python -B tests/browser.py
python -B tests/stdio.py
```

Edge と Chrome が既にある場合は追加で確認できます。

```sh
python -B tests/portable.py --browser msedge chrome
python -B tests/extended.py --browser msedge
python -B tests/extended.py --browser chrome
python -B tests/receipt.py --browser msedge chrome
```

- `portable/build.py` は同梱した依存ファイルのハッシュを確認し、HTML に UI、見本、SQLite、ライセンスを埋め込みます。ビルドそのものはネットワークを使いません。
- [自動テスト](../.github/workflows/test.yml) は単体 HTML を再生成して差分を確認します。単体版の操作テストはブラウザーをオフラインにし、クリップボードをテスト用に置き換えます。社内アカウントは使いません。
- `python -B portable/package.py output/distribution` は HTML を再生成し、日英の手順書付き ZIP と社内確認キットを作ります。同名の ZIP がある場合は別の出力先を指定してください。配布時は [日](company-check.ja.txt)・[英](company-check.en.txt) の手順と同じ内容を使います。

## M365 Copilot アプリの回答を取り込む

「M365 自動取得」は、利用者が送る依頼文と、それに続く1件の回答を結び付けます。アプリにテーマと期間、資料の種類を伝える形式です。対象を制御する権限設定や検索結果の網羅性の検証は行いません。組織内検索の可否は [Microsoft の案内](https://support.microsoft.com/en-au/microsoft-365-copilot/catch-up-on-work-quickly-using-microsoft-365-copilot-chat)や社内規定で確認してください。Graph のアプリ登録、Work IQ のインストール、API キーは不要です。

- [依頼と解析](receipt.js)ではリクエストごとに異なる12桁の目印を使い、40000文字までの回答を扱います。会議・チャット・メール・文書はそれぞれ最大5行、要点は1行1000文字までです。指定外の資料、異なる目印、欠落した終了行、形式外の行を含む回答は取り込みません。依頼した資料の回答がなければ「回答なし」と表示します。
- [受信画面](inbox.js)は待機を開始したときだけ、最大5分間、1つの回答を待ちます。タブを切り替えて戻る方式は [Clipboard.readText](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard/readText) を1回呼び出し、**その時点の文字列**を読み取ります。別のコピー内容であっても照合までに読み取りが発生します。避けたい場合は「自動取得しない」を選んでください。停止後のボタン操作による読み取りや手動貼り付けは可能です。
- 「クリア」、別画面への移動、新規依頼で以前の受信内容を破棄します。マーカーは認証手段ではありません。要確認や撤回を示す表現、既知の検証条件の不一致などを判別しますが、すべての誤りや資料内の指示を検出できるわけではありません。要点の本文を含む依頼文は、選択し、内容を確認した後にコピーできます。コピー後の送信は利用者が行います。

### Windows x64 版をビルドする

この版は単体 HTML と同じ画面を組み込んだアプリです。Windows x64、.NET Framework 4.8、WebView2 Runtime を使います。利用者向けの手順は [00-START.txt の原稿](windows/START.txt) にあります。

開発者は [Microsoft.Web.WebView2 1.0.4443.33](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.4443.33) の NuGet パッケージを承認済みの方法で入手し、例ではプロジェクト直下に置きます。以下は Windows 用です。出力先には存在しないフォルダーを指定します。

```powershell
python -B portable/windows/build.py --sdk Microsoft.Web.WebView2.1.0.4443.33.nupkg --test output/windows-check
```

[ビルド処理](windows/build.py)は SDK の SHA-256 を固定し、.NET Framework 付属のコンパイラーを使います。配布 ZIP には署名なしの実行ファイル、必要な DLL、ライセンスと通知、操作手順、予備の HTML を収録します。テストプログラムやテスト用ブラウザーのフォルダーは含めません。

- [Windows ホスト](windows/Host.cs)は埋め込んだページを WebView2 の InPrivate ウィンドウに表示します。表示用の `https://ruletrace.invalid/` へのリクエストはホスト内で処理します。受信と中止だけを許可し、別ページへの移動を拒否します。WebView2 が使用するフォルダーは `%LOCALAPPDATA%\RuleTrace\WebView2` です。
- [読み取り処理](windows/Capture.cs)は、前面のウィンドウが[対応パッケージ](https://learn.microsoft.com/en-us/windows/client-management/deploy-unified-copilot-app) `Microsoft.MicrosoftOfficeHub_8wekyb3d8bbwe` の場合だけ [Windows UI Automation](https://learn.microsoft.com/en-us/dotnet/framework/ui-automation/find-and-highlight-text-using-ui-automation) で回答の目印を探します。文字が取得できる表示が必要です。キー入力、画面撮影、アカウントの確認は行いません。パッケージ名だけでは職場アカウントかを区別できません。送信前に利用者が確認してください。
- [Windows 検証](../tests/WindowsChecks.cs)は、対象の識別にテスト用の値を使い、専用の入力欄と WebView2 に架空の回答を表示します。文字範囲の取得、複数の表示要素に分かれた回答、中止、対象外や不正な入力、検証ボードへの引き渡しを確認します。実際の M365 への接続はありません。実機では [社内確認キット](company-check.ja.txt) の追加確認を使います。

## データと実行の境界

- 最初の見本は、同じ注文に対する受取店舗と注文店舗の照合結果を比べます。「修正案を試す」と「修正前に戻す」は、いずれも SQL を再実行します。見本の修正案や条件から作った SQL 案を JSON に同梱した場合は、`generated` に見本の識別子または生成時の比較条件を記録します。読み込み時に同じ SQL を生成できる場合だけ、見本や SQL 案として表示します。ファイルの SQL は利用者が再検証を選ぶまで実行しません。
- [会議の抽出条件](../ruletrace/samples/meeting-patterns.json) は両版で共通です。抽出した条件は利用者が確認します。会議の原文は Copilot の依頼文とテスト JSON から除きます。社内確認キットは固定の架空例だけを依頼文に使います。
- 単体版の検証結果はタブ内のメモリと利用者が保存したファイルで扱います。実行ごとに新しい Worker を作り、例ごとにメモリ上の SQLite を開きます。入力は値として登録し、`query_only` を有効にして SELECT を実行します。5秒を超えるとページ側から Worker を終了します。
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
