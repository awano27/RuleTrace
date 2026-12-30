# 単体 HTML 版の開発

配布物は [RuleTrace.html](../RuleTrace.html) だけで動きます。展開後のランタイムにネットワーク、Python、Node、Web サーバーは不要です。Edge または Chrome でローカル HTML、JavaScript、Web Workers、WebAssembly の利用が許可されている環境を対象にします。制限がある場合は [テキスト手順](../RuleTrace-Copilot.txt) を参照してください。

## 再ビルドと動作確認

v0.3.0 は [比較式のパターンと件数制限](../ruletrace/samples/boundaries.json) を Python 版と共有します。対象は `amount`・`order_amount`・`minutes_left` と12桁までの非負整数の直接比較です。金額は1組、時刻は1件ずつ実行し、他の行の失敗を混ぜません。SQL から取り出すのは試す数値です。期待値はユーザーが選択した規則から計算します。

境界例を保存すると `ruletrace-offline-2` を使い、項目と値の組を最大24件記録します。読み込み時に型・範囲・重複を確認し、期待値は毎回計算し直します。従来のファイルも読み込めます。境界例を含まないテストは従来の形式で保存します。

開発用の Python 3.11 以上と、ブラウザーテストに Playwright を使います。プロジェクトのルートで実行します。

```sh
python -B portable/build.py
python -B tests/portable.py --browser chromium
python -B tests/portable.py --browser msedge chrome
```

スクリプトは同梱済みの依存ファイルを照合し、HTML に UI、架空データ、SQL エンジン、ライセンスを埋め込みます。テストは HTML だけを空の一時フォルダーにコピーし、オフラインのブラウザーで実行します。クリップボードはテスト用の代替を使い、書き込み成功と拒否の両方を確認します。アカウントには接続しません。

- `engine.js` が会議の候補を抽出し、期待値を SQL と独立して組み立てます。抽出に使う否定・例外などのパターンは Python 版と [共通](../ruletrace/samples/meeting-patterns.json) です。
- v0.3.0 は少額・高額・1,000円前後の金額を含め、注文の基本例に加え、同じ店舗の異なる注文番号、決済金額だけを変えた例、別の店舗・番号で決済の順序を逆にした例を毎回生成します。キャンセルは期限の前後と、期限から離れた時刻を確認します。旧版の保存形式 `ruletrace-offline-1` を引き続き読み込めます。再検証には現在の版の追加例を使います。
- [自動テスト](../.github/workflows/test.yml) は push とプルリクエスト、手動実行に対応し、HTML の再生成、単体・MCP・ブラウザーテストを行います。
- `worker.js` は毎回新しいメモリ上の SQLite で、固定した架空の表を作成します。読み取り専用に切り替え、対応する SELECT を実行します。処理が5秒を超えた場合、ページ側から Worker を終了します。
- `workflow.js` が2つの依頼文、入力中の状態、JSON の読み書きを扱います。SQL を含めると明示した場合を除き、ファイルには名前と規則や条件を記録します。会議本文を保存しません。クラウド同期や署名付きの承認処理はありません。
- 単体版の `*.ruletrace.json` はブラウザー内で再利用するためのファイルです。Python 版の `*.draft.json`、`*.rule.json` と形式が異なります。
- [sql.js](https://github.com/sql-js/sql.js) 1.17.0 の `dist/sql-wasm-inline.js` を [npm 配布物](https://registry.npmjs.org/sql.js/-/sql.js-1.17.0.tgz) から取得し、[MIT ライセンス](vendor/sql.js/LICENSE) とともに同梱しています。取得時に npm の SHA-512 と照合しています。ビルドは通信を行いません。
