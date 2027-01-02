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
python -B tests/projects.py --browser chromium
python -B tests/app_integration.py --browser chromium
python -B tests/browser.py
python -B tests/stdio.py
```

Edge と Chrome が既にある場合は追加で確認できます。

```sh
python -B tests/portable.py --browser msedge chrome
python -B tests/extended.py --browser msedge
python -B tests/extended.py --browser chrome
python -B tests/receipt.py --browser msedge chrome
python -B tests/projects.py --browser msedge chrome
python -B tests/app_integration.py --browser msedge chrome
```

- `portable/build.py` は同梱した依存ファイルのハッシュを確認し、HTML に UI、見本、SQLite、ライセンスを埋め込みます。ビルドそのものはネットワークを使いません。
- [自動テスト](../.github/workflows/test.yml) は単体 HTML を再生成して差分を確認します。単体版の操作テストはブラウザーをオフラインにし、クリップボードをテスト用に置き換えます。社内アカウントは使いません。
- `python -B portable/package.py output/distribution` は HTML を再生成し、日英の手順書付き ZIP と社内確認キットを作ります。同名の ZIP がある場合は別の出力先を指定してください。配布時は [日](company-check.ja.txt)・[英](company-check.en.txt) の手順と同じ内容を使います。

## M365 Copilot アプリの回答を取り込む

「M365 自動取得」は、利用者が送る依頼文と、それに続く1件の回答を結び付けます。アプリにテーマと期間、資料の種類を伝える形式です。対象を制御する権限設定や検索結果の網羅性の検証は行いません。組織内検索の可否は [Microsoft の案内](https://support.microsoft.com/en-au/microsoft-365-copilot/catch-up-on-work-quickly-using-microsoft-365-copilot-chat)や社内規定で確認してください。Graph のアプリ登録、Work IQ のインストール、API キーは不要です。

- [依頼と解析](receipt.js)ではリクエストごとに異なる12桁の目印を使い、40000文字までの回答を扱います。会議・チャット・メール・文書はそれぞれ最大5行、要点は1行1000文字までです。指定外の資料、異なる目印、欠落した終了行、形式外の行を含む回答は取り込みません。依頼した資料の回答がなければ「回答なし」と表示します。
- [受信画面](inbox.js)は待機を開始したときだけ、最大5分間、1つの回答を待ちます。タブを切り替えて戻る方式は [Clipboard.readText](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard/readText) を1回呼び出し、**その時点の文字列**を読み取ります。別のコピー内容であっても照合までに読み取りが発生します。避けたい場合は「自動取得しない」を選んでください。停止後のボタン操作による読み取りや手動貼り付けは可能です。
- 「クリア」、別画面への移動、新規依頼で以前の受信内容を破棄します。マーカーは認証手段ではありません。要確認や撤回を示す表現、既知の検証条件の不一致などを判別しますが、すべての誤りや資料内の指示を検出できるわけではありません。要点の本文を含む依頼文は、選択し、内容を確認した後にコピーできます。コピー後の送信は利用者が行います。
- 同じ回答に「料率20%」「料率25%」があれば両方を競合として保留し、解消前に決定として渡せないようにします。3桁区切りのカンマ、小数末尾のゼロ、数字の全角・半角をそろえて比較します。「1,000件」と「1000件」、「1.0件」と「1件」は同値です。単位換算や言い換えを含む矛盾を網羅する機能ではありません。保存した要点は受信画面の共有候補から外れ、プロジェクトで確認した版を渡せます。
- 撤回や未決の行と比べるときも小数点を残します。「料率20%」と「料率20.0%は撤回」は競合として扱い、「料率1.5%」と「料率15%は撤回」は区別します。別の回答や保存済みの案件には自動で適用しません。
- M365 が決定と記載しても「確定していません」「調整中」「has not been approved」などは要確認です。「未決済の注文を表示」は画面仕様として扱えます。判定には見落としと誤検知があるため、原資料を確認してください。
- 依頼文のコピー中に「自動取得しない」を選ぶと、その依頼で画面取得やクリップボードの自動読み取りは始まりません。「受信を中止」でも待機を止められます。既に始まったコピー自体は完了することがあります。
- クリップボードへの書き込み中は、この画面で別のコピーを開始できません。処理が終わってから改めてコピーし、送信前に入力内容を確認してください。他のアプリやタブからの書き込みは制御しません。

## 案件と版を利用する

[要件と受入条件](../docs/project-context.md)と[架空案件の確認手順](project-check.ja.txt)に沿って試せます。案件、検索語、共有設定を使って Microsoft 365 を直接検索する仕組みはありません。「再確認」は次の調査のテーマを入力する画面を開きます。依頼文を見てから利用者が送信します。

1. 回答の「プロジェクトに残す」から見出しと要約を確認します。競合・未決は要確認、撤回は既存の項目への記録に限ります。「参照不可」「回答なし」は保存しません。どの資料がどの仕様を変更するかは人が指定します。
2. 新しい資料を同じ項目に関連付け、日付、状態、変更前後を確認します。見出しは固定です。同じ状態で要約が同一なら版を作りません。要確認を解消するときは確認できた新しい条件を書きます。過去の日付には注意を表示します。
3. 現行版を絞り込んで「依頼文を確認」を使います。検索は旧版も対象です。旧版にだけ一致した場合は「履歴」で見られます。絞り込み変更時に依頼文への選択を解除します。
4. 「保存先を変更」で別案件や新規案件を選択できます。HTML では案件ファイルも開けます。元の回答はそのまま、入力途中の要約と確認はリセットします。旧版で保存した決定でも「承認待ち」などの未決表現があれば、履歴を保ったまま共有を保留します。要確認として保存するか、根拠を確かめてから修正してください。

上限は1案件100項目・合計400版、案件名60文字、見出し64文字、要約500文字、変更メモ120文字。入力は1行です。日付不明は `-` として記録します。[確認ルール](privacy.json)は連絡先、URL、認証情報や指示の一部を見つけます。機密判定や原文の正確さは保証しません。

Windows 版は一覧・保存先・共有確認に案件 ID の先頭8文字を表示します。先頭が重複した場合は ID 全体を表示します。依頼文にはこの表示を加えません。開けない案件がある間は名前の重複を確認できないため、回答からの新規保存を含めて新規作成を止めます。読める案件は更新できます。ファイル使用中などの原因を解消し、案件を再読込してから再試行してください。

単体 HTML のデータはタブ内にあります。「ファイルに保存」は案件ごとに全履歴を含む平文の `ruletrace.project/1` JSON を作ります。保存を中止したら再試行できます。ファイルを確認するまで画面の未保存表示を残してください。別タブや以前のファイルの変更を自動で統合しません。同じタブに同名または同じ ID の案件がある場合、ファイルを読み込んでも上書きしません。開く場合は新しいタブを使い、版と出典を確認してください。Windows の暗号化ファイルとは互換性がありません。

### Windows x64 版をビルドする

この版は単体 HTML と同じ画面を組み込んだアプリです。Windows x64、.NET Framework 4.8、WebView2 Runtime を使います。利用者向けの手順は [00-START.txt の原稿](windows/START.txt) にあります。

開発者は [Microsoft.Web.WebView2 1.0.4443.33](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.4443.33) の NuGet パッケージを承認済みの方法で入手し、例ではプロジェクト直下に置きます。以下は Windows 用です。出力先には存在しないフォルダーを指定します。

```powershell
python -B portable/windows/build.py --sdk Microsoft.Web.WebView2.1.0.4443.33.nupkg --test output/windows-check
```

[ビルド処理](windows/build.py)は SDK の SHA-256 を固定し、.NET Framework 付属のコンパイラーを使います。配布 ZIP には署名なしの実行ファイル、必要な DLL、ライセンスと通知、操作手順、予備の HTML を収録します。テストプログラムやテスト用ブラウザーのフォルダーは含めません。

- [Windows ホスト](windows/Host.cs)は埋め込んだページを WebView2 の InPrivate ウィンドウに表示します。表示用の `https://ruletrace.invalid/` へのリクエストはホスト内で処理します。受信・中止と、項目を限定した案件操作を別々に受け付け、別ページへの移動を拒否します。WebView2 が使用するフォルダーは `%LOCALAPPDATA%\RuleTrace\WebView2` です。
- [読み取り処理](windows/Capture.cs)は、前面のウィンドウが[対応パッケージ](https://learn.microsoft.com/en-us/windows/client-management/deploy-unified-copilot-app) `Microsoft.MicrosoftOfficeHub_8wekyb3d8bbwe` の場合だけ [Windows UI Automation](https://learn.microsoft.com/en-us/dotnet/framework/ui-automation/find-and-highlight-text-using-ui-automation) で回答の目印を探します。文字が取得できる表示が必要です。キー入力、画面撮影、アカウントの確認は行いません。パッケージ名だけでは職場アカウントかを区別できません。送信前に利用者が確認してください。
- [Windows 検証](../tests/WindowsChecks.cs)は、対象の識別にテスト用の値を使い、専用の入力欄と WebView2 に架空の回答を表示します。文字範囲の取得、複数の表示要素に分かれた回答、中止、対象外や不正な入力、検証ボードへの引き渡しを確認します。実際の M365 への接続はありません。実機では [社内確認キット](company-check.ja.txt) の追加確認を使います。
- [GitHub Actions](../.github/workflows/test.yml) では Ubuntu の検証に加え、Windows x64 で上記の `--test` を実行します。ホストされたランナーだけで SDK を取得し、ビルド時に固定の SHA-256 と照合します。ランナーに Runtime がない場合だけ [Microsoft の配布手順](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution)に従って署名を確認したセットアップを実行します。配布アプリには自動インストール処理を含めません。

### GitHub Copilot アプリから直接読む

Windows 用 ZIP の `RuleTrace.exe` が案件を管理し、`RuleTrace-MCP.exe` が内容を読み取ります。利用に Python は不要です。[GitHub のアプリ向け案内](https://docs.github.com/en/copilot/how-tos/github-copilot-app/customize-github-copilot-app)では、リポジトリまたは Copilot CLI に設定した MCP サーバーをアプリから利用できます。組織や環境による制限は別に確認してください。

- 案件を開いて「設定例と使い方」を選択します。同梱の実行ファイルの絶対パスと `--project` に続く案件 ID を含む構成を確認します。[GitHub の設定仕様](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers)に沿って、許可された案件専用の `.mcp.json` などの `mcpServers` に項目を追加します。既存設定を上書きせず、端末固有の設定を公開しないでください。
- アプリで対象リポジトリを開き、サーバー名を確認します。案件の「この版を共有」で1時間または8時間許可します。使い終えたら「共有を停止」または「この案件の共有を全て停止」。MCP は [標準入出力](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)を使い、呼び出しごとに現在の許可を調べます。アプリ名やリポジトリの本人性は検証しません。同じ Windows ユーザーでこの設定を使う他のクライアントにも共有内容が見えます。
- 取得した内容を AI がどう扱うかはクライアント側の設定に依存します。過去の会話にある情報は取り消せません。新しい会話から実際のツールの呼び出し結果を確認してください。
- 「共有内容と依頼文を確認」では開いた時点の許可を表示します。コピーする依頼文に本文や PC の設定は入りません。GitHub Copilot が読み取った内容は GitHub Copilot 側で処理されます。許可状態の表示だけでは、呼び出しや受信を証明できません。
- 旧版から移行する場合は先に旧版で共有を停止し、設定が新しい実行ファイルを指すことを確認してクライアントを開き直してください。必要な版だけ再許可します。別の実行ファイルを使う既存の接続や設定を RuleTrace が更新することはありません。

| ツール | 読める内容 |
| --- | --- |
| `get_decisions` | 許可中の決定 |
| `get_open_questions` | 許可中の未決事項。実装の前に確認する質問 |
| `get_changes` | 2版以上ある許可中の項目の現行版と、確認した変更メモ |
| `search_context` | 許可中の現行版で `query` が見出し・要約・変更メモに含まれる項目 |

1回20件までです。最初は `offset` と `pageToken` を省きます。`nextOffset` が数値なら、同じツールと検索語に `offset` としてその値を指定し、直前の応答の `pageToken` も渡します。`nextOffset` が `null` で終了です。途中で共有停止・期限切れ・改訂などにより結果が変わった場合は、それまでのページを破棄して先頭から取り直してください。変更エラーを0件と解釈しないでください。

旧クライアントで `offset` だけを送る場合は、同じサーバープロセスで直前の取得と対応することを確認できた場合に限り継続できます。ページの照合値は共有許可の代わりにはなりません。呼び出しごとに案件を読み直し、現在の許可を確認します。案件切り替えやパスの引数、書き込みの操作はありません。このサーバーは [Python の SQL 用 MCP](../docs/python.md) と独立しています。

### 保存先と復旧

- Windows で案件一覧や案件画面に戻ると、最新の共有状態を確認します。入力中のダイアログは閉じず、確認は閉じた後に行います。読込エラーの場合、共有が続いている可能性があります。再読込して確認してください。
- 個別に停止すると対象の見出しと残り件数を表示します。続けて「この案件の共有を全て停止」を押せます。アプリを終了する前に0件になったことを確認してください。別の画面の変更と重なった場合は、最新の共有内容を確認してから再試行してください。

- 案件は `%LOCALAPPDATA%\RuleTrace\Projects` に [Windows の現在のユーザー向け保護](https://learn.microsoft.com/en-us/dotnet/api/system.security.cryptography.dataprotectionscope?view=netframework-4.8) を使って保存します。同じ Windows アカウントで動く他のソフトウェアからの分離は保証しません。
- 書き込み時に保存済みの世代を確認します。別画面で先に更新した場合は開き直して比較してください。アクセス権や容量の問題、破損時には元ファイルを保持し、他の正常な案件を使えます。ファイルを手で編集しないでください。
- 共有状態は暗号化ファイルと `Access` 内の照合用データの両方が一致する場合にのみ有効です。片方だけを復元したときや更新が途中で止まったときは共有を再確認してください。両方を同時に以前の状態へ戻すと、期限内の共有も戻る可能性があります。復元時は先に MCP を止め、共有状況を確認してから再開してください。
- 「共有状態は未確認」の間、MCP は本文を返さずエラーを通知します。案件の内容を確認し、再読込で解消しない場合は「この案件の共有を全て停止」で許可を解除します。停止の完了を確認してから、許可が必要な項目だけを再度共有してください。停止も確認できない場合はサーバーの利用を中断し、端末の管理担当に確認します。
- 共有停止を確認できないときは、画面上部に案件数を表示します。「停止状況を確認」で対象を順に開き、案件の「再読込」や停止の再試行で残り件数を確かめます。停止結果を確認するまでは画面全体の再読み込みを止め、終了時にも警告します。終了を選ぶと画面の警告は消えますが、共有は継続する可能性があります。再起動時は各案件の共有内容を確認してください。
- `--test` は専用の保存先に架空の案件を作り、[Windows 操作チェック](../tests/WindowsChecks.cs) と [MCP SDK による確認](../tests/project_mcp.py) を実行します。出力先にあるテスト用プログラム、架空データ、ブラウザーのプロファイルは配布 ZIP に含みません。配布用の実行ファイルの通信形式だけを調べる場合は `python -B tests/project_mcp.py 展開先 --wire-only` を使います。この確認では架空の新規 ID を使い、既存案件を列挙しません。

## 両アプリで確認する

[連携要件](../docs/copilot-app-integration.md)に対応する[確認票](../docs/copilot-app-acceptance.md)を日英両方の画面と ZIP に同梱しています。「社内確認キット」→「連携結果を記録」を開きます。

- 「端末内の予行」は回答の書式・保存・再調査だけを扱います。「両アプリと架空メモ」で実アプリの受け渡しを確認できます。資料の検索まで試す場合は、許可された架空の資料を用意し「両アプリと社内の架空資料」を選びます。
- 確認票の指示と正解は `06-acceptance.ja.md` にあります。単体 HTML でも「連携結果を記録」→「確認手順を開く」から手順を読んで「練習用コードを保存（ZIP）」が使えます。GitHub Copilot の練習用作業先には `07-practice` 内の2ファイルだけを使ってください。バンドルの親フォルダー全体を対象にしないでください。テストは意図的に境界と料率の違いを見逃します。
- 「試した RuleTrace」で単体 HTML と Windows 版を区別します。試した範囲・取り込み方法・渡し方・資料ごとに別の確認票が開きます。画面からの取得と MCP は Windows 版の確認票で記録します。どちらの版でも両方の結果を開けます。
- 不合格・制限ありの項目は、理由と該当する操作を選びます。複数の操作を記録でき、未選択の項目が残っていても途中保存できます。合格・未確認への変更で理由と操作を取り除きます。受信本文・案件名・ローカルパスは記録しません。
- V4 の再起動前に「この経路の結果を保存」を押し、保存先の JSON を確認してから「保存したファイルを確認しました」を押します。再起動後は「保存した結果を開く」で再開できます。同じ版・経路に既存の記録があるときは、すべて未確認に訂正した場合も置き換え前に確認します。
- v0.7.2-preview の `ruletrace-app-check/2` は `platform` に `html` または `windows` を、選んだ操作を各項目の `operations` に記録します。旧 v0.7.0-preview・v0.7.1-preview の `ruletrace-app-check/1` は「使用版は未記録（旧版）」として独立して開き、再保存時も元のバージョンと `unknown` を保持します。形式や選択肢が不正なファイル、別項目の操作や重複を含むファイル、32 KiB を超えるファイルは拒否します。
- 読み込んだ判定から集計を計算し直します。自己申告欄は未チェックに戻り、元の版番号は再保存しても変わりません。異なる版を試す場合は新しい確認票を使います。ブラウザーの永続ストレージには保存しません。
- `stage_results` は資料の参照、取り込み、引き渡し、開発・再調査を分けて集計します。予行では空です。`route_pass_self_reported` は該当する I・V・H・G がすべて合格で、利用者が受け渡しを確認した場合に限り真になります。資料を参照できなかった場合やモデルが調査を誤った場合も、成立した経路を区別できます。
- `source_to_development_self_reported` はさらに、対象の資料と D1・D2 が合格し、同じ架空資料で版管理を含む一連の操作を行ったことを別途申告した場合だけ真です。`service_connection_verified` は常に偽です。実際の利用可否は会社環境で判定してください。SQL 確認用の記録とは独立しています。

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
