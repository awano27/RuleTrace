# RuleTrace

**売上は合っているのに、決済の相手が違う。** 会議で決めた照合条件と現行SQLを、架空の注文と決済で比べます。

## インストール不要版 v0.2.0

**[RuleTrace.html をダウンロード](https://github.com/awano27/RuleTrace/releases/download/v0.2.0/RuleTrace.html)**　｜　[手順書付き ZIP](https://github.com/awano27/RuleTrace/releases/download/v0.2.0/RuleTrace-Portable-v0.2.0.zip)　｜　[リリースと検証用ハッシュ](https://github.com/awano27/RuleTrace/releases/tag/v0.2.0)

保存した `RuleTrace.html` を Edge または Chrome で開きます。ZIP の場合は先に展開してください。画面左の「Copilot 連携」から手順を確認できます。Python、Node.js、MCP、Work IQ、Graph API の設定は不要です。2つの Copilot への受け渡しにはコピーと貼り付けを使います。

1. **M365 から取り込む** を押して依頼文をコピーし、M365 Copilot で会議の決定事項を抽出します。手元にある要約からも始められます。
2. 回答を貼り付け、検証する候補と条件を選びます。最初は見本 SQL と架空データで比較します。
3. **GitHub Copilot に渡す** で内容を確認し、GitHub Copilot Desktop App の対象プロジェクトに貼り付けます。会議原文や入力 SQL は依頼文に含めません。選んだ条件を共有してよいか確認してください。
4. **回答を貼り付け** で SQL を入力し、再検証します。SQL のコードブロックが1つあれば、回答ごと貼り付けられます。検証対象はこの SQL です。Copilot が書き換えた SQL と元のコードが同じ動作かどうかは、別途確認してください。

検証はブラウザー内で完結します。各 Copilot の利用には、そのサービスにアクセスできる環境が必要です。タブを閉じる前に必要な条件を JSON に保存してください。次回は「テスト一覧」から読み込めます。入力 SQL の同梱は任意です。組織がローカル HTML、JavaScript、Web Workers、WebAssembly を制限している場合は [テキストだけで行うレビュー手順](RuleTrace-Copilot.txt) を使えます。

[単体版の開発と検証](portable/README.md) · [MIT License](LICENSE)

![単体版の Copilot 連携画面](docs/portable-guide.png)

## Python 版 v0.1.0

ここからは、プロジェクトの SQL ファイルや CSV を扱う場合、MCP でツールを呼び出す場合、Git や CI でテストを共有する場合の手順です。

[Windows で起動](start.cmd) · [スマートフォン幅の画面](docs/mobile.png) · [GitHub Copilot の設定例](templates/mcp.json)

![注文 O1 と O2 の決済の入れ替わりを、赤い実線と青い破線で示す検証ボード](docs/board.png)

### まず試す

Python 3.11 以上が必要です。UI と単体コマンドは Python の標準ライブラリだけで動きます。ZIP を展開し、Windows では `start.cmd` をダブルクリックします。端末からは、この README があるフォルダーで次を実行します。

```sh
python -B -m ruletrace serve
```

ブラウザーで [ローカル画面](http://127.0.0.1:8765/) が開きます。既に使用中のポートがある場合は、起動時に表示された URL を使ってください。終了は端末で Ctrl+C。サーバーは 127.0.0.1 にだけ接続を受け付けます。

1. **検証ボードで取り違えを探す。** 2件で合計8,000円。青い破線では O1 に P1 が対応し、現行SQLの赤い実線では O1 に P2 が対応します。「入力データ」で、別の店舗にも同じ注文番号があることを確認できます。
2. **修正案を試す。** 「SQL を確認」→「エディターに反映」→「このSQLで再検証」。注文店舗で照合すると2件とも一致します。注文番号の条件だけを削ると、同じ店舗に `00123` と `123` がある追加例で4件に増えることも確認できます。
3. **別の会議を試す。** 「会議を取り込む」→「サンプルを入力」→「候補を抽出」。キャンセルの候補を選択して「条件を確認」→「この条件で比較」。無料期限の1分前、期限ちょうど、1分後、予約時刻を比較します。
4. **条件を残す。** 「テストを保存」で、このブラウザーにテスト名、条件、対象パス、内容の識別値を保存します。次回は「テスト一覧」から再実行できます。入力SQLはこのタブ内での試行用です。保存後の再実行は対象ファイルを読み直します。

## 何を取り込めるか

| 入り口 | 操作 | 取り込むもの |
| --- | --- | --- |
| Microsoft 365 Copilot、手書きのメモ | 「会議を取り込む」で貼り付け、または UTF-8 の TXT、MD、VTT、JSON を選択 | 決定事項を表す日本語の行 |
| Work IQ | 読み取り権限のある会議の決定事項を取り出して貼り付ける | [Work IQ](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/cli) が取得した抜粋 |
| Teams の会議要約 | Graph の応答 JSON を読み込む、または下記の任意コマンドを使う | `meetingNotes` とその子項目。`actionItems` は確定事項として処理しない |
| GitHub Copilot | MCP ツール `meeting_rules` の出力 JSON を読み込む | 規則の候補、競合、保留数 |

**v0.1 の対応範囲** は次の2種類です。抽出はローカルでのキーワード照合です。推論モデルの契約は不要です。発言の文脈や否定表現すべてを判別できるわけではありません。候補と原文を人が照合してください。

- 「決済は注文店舗と注文番号で照合する」「決済は受取店舗と注文番号で照合する」
- 「予約の24時間前まで無料。それ以降のキャンセル料は50%。」「予約の24時間前より前は無料。それ以降のキャンセル料は50%。」時間と割合を同じ行に記載してください。時間は1～720、割合は1～100の整数に対応します。

保留や未確定を示す行を除き、同種の条件が競合すると選択を求めます。正解が決まっていなければ「保留」を選びます。同じ店舗でしか受け取れない場合は「この状況は起こり得ない」を選び、制約の記録を保存できます。どちらの案も違う場合は「どちらでもない場合」を開き、架空の O1 と O2 に期待する決済を指定できます。これは表示中の例だけに適用し、追加検証には選択した規則を使います。

### Teams から直接取得する場合だけ

管理者の許可、適切な Microsoft Graph のアクセス権、対象ユーザーの Microsoft 365 Copilot ライセンス、文字起こしまたは録画によって生成された会議インサイトが必要です。[Microsoft の説明](https://learn.microsoft.com/en-us/microsoftteams/platform/graph-api/meeting-transcripts/meeting-insights)で対象の会議と条件を確認してください。Copilot の全チャット履歴を同期する機能はありません。

承認済みの環境で `RULETRACE_GRAPH_TOKEN` がプロセスに提供されているときだけ実行します。トークンを引数、会議メモ、リポジトリ、MCP の設定に書かないでください。以下の2つの ID は実行環境に合わせます。

```sh
python -m ruletrace graph USER_ID ONLINE_MEETING_ID
```

この操作だけが外部の `graph.microsoft.com` に接続します。一覧と各インサイトの詳細を取得し、候補の JSON を標準出力に返します。必要なら出力を「会議を取り込む」に貼り付けてください。1ページ・25件以内に限定し、取得漏れがあり得るときは中止します。サインインや権限付与は行いません。アカウントを接続できない環境では貼り付けで試せます。

## 自分のプロジェクトで使う

開発環境にインストールする場合は、信頼できる作業コピーで `python -m pip install .` を実行します。以下の例はこの README と同じフォルダーを基準にしています。別のフォルダーを対象とする場合は `python -m ruletrace --root C:/work/my-project serve --sql queries/orders.sql` のように指定します。パスはプロジェクトからの相対パスで、区切り文字は `/` です。

```sh
python -m ruletrace serve --sql examples/fixed.sql --schema ruletrace/samples/schema.json
python -m ruletrace serve --kind cancel --sql ruletrace/samples/cancel.sql --port 8766
```

スキーマは [schema.json](ruletrace/samples/schema.json) をコピーして作ります。列名は変更できます。役割は記載順で決まります。名前は英数字と下線で指定してください。

| 表 | 入力列の順序 | SELECT の出力 |
| --- | --- | --- |
| 注文 | 行ID、注文店舗、受取店舗、注文番号、注文金額 | 注文ID、決済ID、決済金額 |
| 決済 | 行ID、決済店舗、参照番号、決済金額 | 注文側と同じ SELECT に含める |
| 予約 | `bookings(booking_id, minutes_left)` 固定 | 予約ID、料率（整数%） |

ID とキーは TEXT、金額は最小通貨単位の INTEGER。空欄の扱いは表ごとに `blank` で `null` または `empty` を選びます。制約には一意性、非 NULL、値域、同一行内の等値・不等値、他表への参照を指定できます。`confirmed: true` の制約だけを例の絞り込みに使います。`source` は `human`、`copilot`、`answer` です。提案段階の制約は `confirmed: false` としてください。

SQLite で実行できる別名付き2表の等値 INNER JOIN と、予約の CASE 式を対象とします。注文と決済は1対1に限定します。SELECT は6,000文字まで、実行は1文あたり約0.4秒、結果は500行以内です。入れ子、外部ファイルの参照、一般の文字列リテラル、書き込みなどは対象外です。実行環境はメモリ上の SQLite です。本番DBの方言や文字照合の違いは、本番と同じDB製品でも確認してください。

### ターミナルだけで比較、仮承認、再実行する

```sh
python -m ruletrace notes ruletrace/samples/meeting.txt --source workiq
python -m ruletrace compare --sql examples/fixed.sql --rule order --out orders.draft.json
python -m ruletrace approve orders.draft.json --out orders.rule.json
python -m ruletrace check orders.rule.json
```

`compare` は候補を返すため終了コードは通常 2 です。`approve` は対話端末でのみ実行できます。表示された入力と期待値を読み、選択肢、回答者のアカウント名、根拠の管理番号を入力し、`SAVE` で仮承認します。新しいファイルだけを作成します。既存ファイルは上書きしません。未確認の条件は再比較が必要です。実データや原文を回答欄に入力しないでください。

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

### ローカルの CSV で件数を比べる

```sh
python -m ruletrace compare --sql examples/fixed.sql --orders-csv C:/private/orders.csv --payments-csv C:/private/payments.csv
```

2ファイルを明示した場合だけ読み込みます。UTF-8 の CSV が既定です。`--encoding cp932` と `--tsv` も使えます。先頭行はスキーマの列名と同じ順序、各表500件までです。結果は確認済み制約ごとの違反行数と、片方だけにある結果の件数です。実データの値やパスはテストに保存しません。実データは Copilot の作業フォルダー外、できれば AI ツールからアクセスできない権限の別環境に置いてください。RuleTrace が管理できるのは自分の処理と出力だけです。

## GitHub Copilot デスクトップアプリと併用する

[GitHub の公式ガイド](https://docs.github.com/en/copilot/how-tos/github-copilot-app/customize-github-copilot-app)では、リポジトリまたは Copilot CLI に設定した MCP サーバーをアプリから利用できます。RuleTrace の画面はブラウザーで並べて開きます。MCP Apps の有効化は不要です。

1. 組織で許可された仮想環境で `python -m pip install ".[copilot]"` を実行します。UI 単体では不要です。
2. [設定例](templates/mcp.json) の Python と対象プロジェクトのパスを絶対パスに変更し、[GitHub の設定手順](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers)に沿って既存の設定に追加します。既存設定の上書きに注意してください。
3. Copilot に「RuleTrace の replay_rule で examples/order.rule.json を再実行し、どの注文と決済の組が異なるか説明してください」と依頼します。

登録情報は名前 `ruletrace`、バージョン 0.1.0、ローカル stdio、起動コマンドは設定例を参照してください。組織がレジストリを制限する場合は、管理者に配布元、対象リポジトリ、バージョン、起動コマンド、次の3ツールの確認を依頼します。組織の制限下で利用できない場合も単体コマンドが使えます。

| MCP ツール | 用途 |
| --- | --- |
| `meeting_rules` | 権限のある短い仕様文を候補に変換 |
| `compare_sql` | 対象 SQL と架空の入力・期待値を比較 |
| `replay_rule` | 仮承認済みの JSON から SQL を読み直して再実行 |

MCP に回答、承認、ファイル保存、CSV 参照、Graph 取得の操作はありません。Copilot 自身の会話・ツール入出力には組織のサービス利用条件が適用されます。会議原文や非公開情報を Copilot に渡す前に情報管理規程を確認してください。

## チームで引き継ぐ

[Copilot 用の指示](templates/copilot-instructions.md)は `.github/copilot-instructions.md` に統合できます。[GitHub Actions 用の雛形](templates/check.yml)はこのリポジトリをルートとして使う場合の例です。導入時に `.github/workflows/` に配置し、別のプロジェクトなら信頼するバージョンの RuleTrace を CI 環境に用意します。SQL と保存物を分けて一覧にし、変更した仮承認を別途レビューする想定です。

仮承認は内容のハッシュに結び付けます。この仕組みで本人確認や意図的な書き換えの防止はできません。`.github/CODEOWNERS` に、例えば `/rules/ @your-org/data-reviewers` を指定し、保護ブランチで担当者のレビューを必須にしてください。CI だけで承認を確定しません。

## 検証と制限

```sh
python -B -m unittest discover -s tests -v
python -m pip install ".[test]"
python -m playwright install chromium
python -B tests/browser.py
python -B tests/stdio.py
```

ブラウザーテストは実際にボタンを操作し、端末幅別の画面を `output/` に出力します。MCP テストは Python SDK から別プロセスのサーバーを起動します。Graph は架空の応答を使ってテストします。

注文の例は内蔵した各表2行のパターンを使います。制約に沿う例を探し、異なる店舗への入れ替わりと、可能な場合は同じ店舗で異なる番号の例を検査します。探索は有限で、あらゆる SQL や入力に対する正しさを保証しません。自動生成する結合条件の変更は最大20案を診断します。これらは実際に選んだ規則の代わりに合否を決めません。

### データの扱い

- ブラウザーから送った要約と編集中の SQL はローカル処理に使います。実行履歴はタブのメモリ上で直近50件です。ブラウザーで保存した条件は同じ端末・ブラウザー・ポート・作業フォルダーで復元できます。
- 共有する JSON にはスキーマ、制約、架空データ、期待値、対象ファイルへの相対パス、規則、既知の誤りが含まれます。仮承認後はアカウント名、参照番号、日付も含みます。共有前に内容を確認してください。
- 対象の業務DBに接続する機能はありません。GUI と検証処理をローカルで使うときは、Python パッケージを追加インストールする必要もありません。
