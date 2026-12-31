# RuleTrace の Python 版を使う

[トップページ](../README.md) · [コマンドで比較する](#コマンドで比較する) · [CSV を調べる](#ローカルの-csv-で件数を比べる) · [MCP を設定する](#github-copilot-デスクトップアプリと併用する)

SQL ファイルを更新するたびに同じテストを実行したい場合や、自分の列名・CSV を使う場合は Python 版 v0.3.0 を使います。ブラウザーで SQL を貼り付けて試すだけなら、[インストール不要版](../README.md) で始められます。

## 起動する

Python 3.11 以上が必要です。[ソース一式](../) を用意し、`pyproject.toml` のあるフォルダーでこのページのコマンドを実行します。UI と単体コマンドは Python の標準ライブラリだけで動きます。

Windows では [start.cmd](../start.cmd) をダブルクリックします。端末から起動するときは次を実行します。

```sh
python -B -m ruletrace serve
```

ブラウザーで [ローカル画面](http://127.0.0.1:8765/) が開きます。既に使用中のポートがある場合は、起動時に表示された URL を使ってください。終了するには端末で Ctrl+C を押します。サーバーは 127.0.0.1 にだけ接続を受け付けます。

![Python 版で注文と決済を比較する画面](board.png)

[スマートフォン幅の画面を見る](mobile.png)

## 見本で操作を試す

1. **検証ボードで取り違えを探す。** 2件で合計8,000円。青い破線では O1 に P1 が対応し、現行SQLの赤い実線では O1 に P2 が対応します。「入力データ」で、別の店舗にも同じ注文番号があることを確認できます。
2. **修正前後を比べる。** 「修正案を試す」で受取店舗から注文店舗に変えると、2件の合計は同じまま全7例で一致します。「修正前に戻す」で何度でも試せます。元の SQL ファイルは変更しません。「SQL を確認」で注文番号の条件だけを削ると、同じ店舗に `00123` と `123` がある追加例で4件に増えることも確認できます。
3. **別の会議を試す。** 「会議を取り込む」→「サンプルを入力」→「候補を抽出」。キャンセルの候補を選択して「条件を確認」→「この条件で比較」。無料期限の1分前、期限ちょうど、1分後、予約時刻を比較します。
4. **条件を残す。** 「テストを保存」で、このブラウザーにテスト名、条件、対象パス、内容の識別値を保存します。次回は「テスト一覧」から再実行できます。単体 HTML 版の `*.ruletrace.json` と、Python 版の `*.draft.json`、`*.rule.json` は別形式です。入力SQLはこのタブ内での試行用です。保存後の再実行は対象ファイルを読み直します。

## 何を取り込めるか

| 入り口 | 操作 | 取り込むもの |
| --- | --- | --- |
| Microsoft 365 Copilot、手書きのメモ | 「会議を取り込む」で貼り付け、または UTF-8 の TXT、MD、VTT、JSON を選択 | 決定事項を表す日本語・英語の行 |
| Work IQ | 読み取り権限のある会議の決定事項を取り出して貼り付ける | [Work IQ](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/cli) が取得した抜粋 |
| Teams の会議要約 | Graph の応答 JSON を読み込む、または下記の任意コマンドを使う | `meetingNotes` とその子項目。`actionItems` は確定事項として処理しない |
| GitHub Copilot | MCP ツール `meeting_rules` の出力 JSON を読み込む | 規則の候補、競合、保留数 |

**会議から候補を作れる規則** は次の2種類です。抽出はローカルでのキーワード照合です。推論モデルの契約は不要です。発言の文脈や否定表現すべてを判別できるわけではありません。候補と原文を人が照合してください。

- 「決済は注文店舗と注文番号で照合する」「決済は受取店舗と注文番号で照合する」
- 「予約の24時間前まで無料。それ以降のキャンセル料は50%。」「予約の24時間前より前は無料。それ以降のキャンセル料は50%。」期限と料率を1行に書くか、次の行を「それ以降」などで始めます。時間は1～720、料率は1～100の整数に対応します。日単位は24時間に換算します。
- 英語の例は「Match payments by ordering store and order number.」「Cancellations are free at least 48 hours before the booking, otherwise 25%.」です。

保留や未確定を示す行を除き、同種の条件が競合すると選択を求めます。正解が決まっていなければ「保留」を選びます。同じ店舗でしか受け取れない場合は「この状況は起こり得ない」を選び、制約の記録を保存できます。どちらの案も違う場合は「どちらでもない場合」を開き、架空の O1 と O2 に期待する決済を指定できます。これは表示中の例だけに適用し、追加検証には選択した規則を使います。

### Teams から直接取得する場合だけ

管理者の許可、適切な Microsoft Graph のアクセス権、対象ユーザーの Microsoft 365 Copilot ライセンス、文字起こしまたは録画によって生成された会議インサイトが必要です。[Microsoft の説明](https://learn.microsoft.com/en-us/microsoftteams/platform/graph-api/meeting-transcripts/meeting-insights)で対象の会議と条件を確認してください。Copilot の全チャット履歴を同期する機能はありません。

承認済みの環境で `RULETRACE_GRAPH_TOKEN` がプロセスに提供されているときだけ実行します。トークンを引数、会議メモ、リポジトリ、MCP の設定に書かないでください。以下の2つの ID は実行環境に合わせます。

```sh
python -m ruletrace graph USER_ID ONLINE_MEETING_ID
```

この操作だけが外部の `graph.microsoft.com` に接続します。一覧と各インサイトの詳細を取得し、候補の JSON を標準出力に返します。必要なら出力を「会議を取り込む」に貼り付けてください。1ページ・25件以内に限定し、取得漏れがあり得るときは中止します。サインインや権限付与は行いません。アカウントを接続できない環境では貼り付けで試せます。

## 自分のプロジェクトで使う

開発環境にインストールする場合は、信頼できる作業コピーで `python -m pip install .` を実行します。以下の例はリポジトリのルートを基準にしています。別のフォルダーを対象とする場合は `python -m ruletrace --root C:/work/my-project serve --sql queries/orders.sql` のように指定します。パスはプロジェクトからの相対パスで、区切り文字は `/` です。

```sh
python -m ruletrace serve --sql examples/fixed.sql --schema ruletrace/samples/schema.json
python -m ruletrace serve --kind cancel --sql ruletrace/samples/cancel.sql --port 8766
```

スキーマは [schema.json](../ruletrace/samples/schema.json) をコピーして作ります。列名は変更できます。役割は記載順で決まります。名前は英数字と下線で指定してください。

| 表 | 入力列の順序 | SELECT の出力 |
| --- | --- | --- |
| 注文 | 行ID、注文店舗、受取店舗、注文番号、注文金額 | 注文ID、決済ID、決済金額 |
| 決済 | 行ID、決済店舗、参照番号、決済金額 | 注文側と同じ SELECT に含める |
| 予約 | `bookings(booking_id, minutes_left)` 固定 | 予約ID、料率（整数%） |

ID とキーは TEXT、金額は最小通貨単位の INTEGER。空欄の扱いは表ごとに `blank` で `null` または `empty` を選びます。制約には一意性、非 NULL、値域、同一行内の等値・不等値、他表への参照を指定できます。`confirmed: true` の制約だけを例の絞り込みに使います。`source` は `human`、`copilot`、`answer` です。提案段階の制約は `confirmed: false` としてください。

SQLite で実行できる別名付き2表の等値 INNER JOIN と、予約の CASE 式を対象とします。注文と決済は1対1に限定します。SELECT は6,000文字まで、実行は1文あたり約0.4秒、結果は500行以内です。入れ子、外部ファイルの参照、一般の文字列リテラル、書き込みなどは対象外です。実行環境はメモリ上の SQLite です。本番DBの方言や文字照合の違いは、本番と同じDB製品でも確認してください。

## SQL から境界例を作って再実行する

例えば注文と決済の見本に `WHERE p.amount <> 1739` を加えると、金額1,738円・1,739円・1,740円を1件ずつ試します。`analysis.terms` は検出した条件、`probes` 内の `point` は試した値、`diff` は実際の比較結果です。SQL から期待値を推測することはありません。

注文・決済金額または予約までの分数について、直接比較、左右を逆にした比較、`BETWEEN`、`IN`、単純な `CASE`、整数の加減算などから、異なる境界値を先頭から4つまで選びます。生成値は0から1兆です。制約で生成できない値は `analysis.unavailable` に、検出した未対応の式は `analysis.partial` に、上限超過は `analysis.truncated` に記録します。判定は実行した例の範囲です。

`compare --out` は差異が出た境界例を下書きに含めます。SQL 由来の数値も入るため、保存先や共有範囲を確認してください。画面では「差異をテストに残す」を使います。新しい例がある場合はテスト本体の形式が2になります。`approve` は保存済みの入力と期待値を規則から再生成して照合し、`check` は SQL 修正後もその値で再検証します。従来の形式1も読み込めます。

## ブラウザー版のカスタムルールを使う

単体版の「カスタムルール」または Python 版の同じ画面から、`ruletrace-offline-3` 形式の JSON を保存します。テストする SQL を UTF-8 で別ファイルに置き、プロジェクト直下から実行します。

```sh
python -m ruletrace custom examples/shipping.json --sql examples/shipping.sql
python -m ruletrace custom examples/member.json --sql examples/member.sql
```

`--sql` は必須です。JSON に同梱した SQL はコマンドでは使いません。正常時は終了コード0、差異は1、形式・実行エラーは3です。`failed` は1始まりの例番号、`partial` は境界値の検出に制限があったかを示します。標準出力に入力行、回答本文、表名は含めません。検証の結果を保存しても承認済みテストにはなりません。

[表と期待値の形式、型、上限](../portable/README.md) を確認してください。Python 版の「カスタムルール」もタブ内で編集し、JSON のダウンロードと再読み込みで引き継ぎます。注文・決済の `--schema` と別の仕組みです。社内確認キットと表名の割り当て案内は単体 HTML 版にあります。

## コマンドで比較する

```sh
python -m ruletrace notes ruletrace/samples/meeting.txt --source workiq
python -m ruletrace compare --sql examples/fixed.sql --rule order --out orders.draft.json
python -m ruletrace approve orders.draft.json --out orders.rule.json
python -m ruletrace check orders.rule.json
```

`notes` と `compare` は確認前の候補を返すため、正常に候補が表示された場合も終了コードは 2 です。`approve` は対話端末でのみ実行できます。表示された入力と期待値を読み、選択肢、回答者のアカウント名、根拠の管理番号を入力し、`SAVE` で仮承認します。新しいファイルだけを作成します。既存ファイルは上書きしません。未確認の条件は再比較が必要です。実データや原文を回答欄に入力しないでください。

- すぐに再実行だけ試す場合は `python -m ruletrace check examples/order.rule.json`。同梱例の回答者・管理番号は架空です。
- `--mode same` は同一店舗限定、`different` は別店舗限定、`unconfirmed` は未確認。`--origin` は `machine`、`human`、`copilot`、`saved` から選べます。
- `--kind cancel --rule inclusive --hours 24 --fee 50` で期限を含めます。`exclusive` で期限ちょうどを有料とします。
- `python -m ruletrace check orders.rule.json --base BASE_SHA` で Git の基準コミットにある SQL と比較します。変更前と今回の結果、SQL と保存物の変更を分けて表示します。基準と一致した保存物は `baseline`、その他の仮承認は `provisional` です。信頼できる保護ブランチのコミットを指定してください。

| 終了コード | 判定 | 意味 |
| --- | --- | --- |
| 0 | pass | 確認したテストの全例が一致 |
| 1 | fail | 確認したテストに違反 |
| 2 | review | 候補、未確定、保存物の変更などで人の確認が必要 |
| 3 | unknown | 入力不備、未対応SQL、実行不能など |
| 4 | same | 制約の下で店舗の違いを示す例が見つからない。合格は未確定 |

## ローカルの CSV で件数を比べる

```sh
python -m ruletrace compare --sql examples/fixed.sql --orders-csv C:/private/orders.csv --payments-csv C:/private/payments.csv
```

2ファイルを明示した場合だけ読み込みます。UTF-8 の CSV が既定です。`--encoding cp932` と `--tsv` も使えます。先頭行はスキーマの列名と同じ順序、各表500件までです。結果は確認済み制約ごとの違反行数と、片方だけにある結果の件数です。実データの値やパスはテストに保存しません。実データは Copilot の作業フォルダー外、できれば AI ツールからアクセスできない権限の別環境に置いてください。RuleTrace が管理できるのは自分の処理と出力だけです。

## GitHub Copilot デスクトップアプリと併用する

[GitHub の公式ガイド](https://docs.github.com/en/copilot/how-tos/github-copilot-app/customize-github-copilot-app)では、リポジトリまたは Copilot CLI に設定した MCP サーバーをアプリから利用できます。RuleTrace の画面はブラウザーで並べて開きます。MCP Apps の有効化は不要です。

1. 組織で許可された仮想環境で `python -m pip install ".[copilot]"` を実行します。UI 単体では不要です。
2. [設定例](../templates/mcp.json) の Python と対象プロジェクトのパスを絶対パスに変更し、[GitHub の設定手順](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers)に沿って既存の設定に追加します。既存設定の上書きに注意してください。
3. Copilot に「RuleTrace の replay_rule で examples/order.rule.json を再実行し、どの注文と決済の組が異なるか説明してください」と依頼します。

登録名は `ruletrace`、接続方式はローカル stdio です。RuleTrace の版は `pyproject.toml` で確認できます。接続時に報告されるサーバーのバージョンは MCP SDK の版と一致する場合があります。組織がレジストリを制限する場合は、管理者に配布元、対象リポジトリ、バージョン、起動コマンド、次の3ツールの確認を依頼します。組織の制限下で利用できない場合も単体コマンドが使えます。

| MCP ツール | 用途 |
| --- | --- |
| `meeting_rules` | 権限のある短い仕様文を候補に変換 |
| `compare_sql` | 対象 SQL と架空の入力・期待値を比較。画面の依頼文には選択した店舗制約や期限・料率を含めます。比較対象は登録したファイルです |
| `replay_rule` | 仮承認済みの JSON から SQL を読み直して再実行 |

MCP は、自動検出した境界例について既定で件数と差異だけを返します。`compare_sql` で `points` に明示した値は、入力例と期待値も返します。例えば `[{"field":"payment","value":1739}]` は決済金額1,739円です。保存済みの値を含む `replay_rule` の応答でも、境界例の数値は伏せます。

MCP に回答、承認、ファイル保存、CSV 参照、Graph 取得の操作はありません。Copilot 自身の会話・ツール入出力には組織のサービス利用条件が適用されます。会議原文や非公開情報を Copilot に渡す前に情報管理規程を確認してください。

## チームで引き継ぐ

[Copilot 用の指示](../templates/copilot-instructions.md)は `.github/copilot-instructions.md` に統合できます。[GitHub Actions 用の雛形](../templates/check.yml)はこのリポジトリをルートとして使う場合の例です。導入時に `.github/workflows/` に配置し、別のプロジェクトなら信頼するバージョンの RuleTrace を CI 環境に用意します。SQL と保存物を分けて一覧にし、変更した仮承認を別途レビューする想定です。

仮承認は内容のハッシュに結び付けます。この仕組みで本人確認や意図的な書き換えの防止はできません。`.github/CODEOWNERS` に、例えば `/rules/ @your-org/data-reviewers` を指定し、保護ブランチで担当者のレビューを必須にしてください。CI だけで承認を確定しません。

## 検証と制限

```sh
python -B -m unittest discover -s tests -v
python -m pip install ".[test]"
python -m playwright install chromium
python -B tests/browser.py
python -B tests/stdio.py
```

ブラウザーテストは実際にボタンを操作し、画面を `output/` に出力します。MCP テストは Python SDK から別プロセスのサーバーを起動します。Graph は架空の応答を使ってテストします。

Python 版 v0.3.0 は、注文と決済の各表2行で店舗の入れ替わり、同じ店舗の異なる注文番号、異なる決済金額、少額・高額・1,000円付近、店舗・番号と決済順を変えた例を検査します。予約の例は、期限の前後と離れた時刻を使います。確認済みの制約に沿って例を作れなかった場合、`skipped` に種類を記録し、実行した例だけで合否を判定します。

`suiteVersion: 4` の追加例は実行時に生成します。既存の承認ファイルとその照合値は変わりません。旧版で通っていた SQL でも、再実行時に追加例で差異が出ると `fail` になります。基本例の `diff` と、追加例を含む `allMatch` を区別してください。探索は有限で、あらゆる入力に対する正しさは保証しません。結合条件を自動で変えた最大20案は診断にだけ使います。

### データの扱い

- ブラウザーから送った要約と編集中の SQL はローカル処理に使います。実行履歴はタブのメモリ上で直近50件です。ブラウザーで保存した条件は同じ端末・ブラウザー・ポート・作業フォルダーで復元できます。
- 共有する JSON にはスキーマ、制約、架空データ、期待値、対象ファイルへの相対パス、規則、既知の誤りが含まれます。仮承認後はアカウント名、参照番号、日付も含みます。共有前に内容を確認してください。
- 対象の業務DBに接続する機能はありません。GUI と検証処理をローカルで使うときは、Python パッケージを追加インストールする必要もありません。
