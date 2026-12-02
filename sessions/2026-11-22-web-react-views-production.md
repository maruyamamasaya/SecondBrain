# Web主要画面のReact表示移行と本番反映

- Date: 2026-11-22
- Project Context: MATCH。既存Webの外観・機能とS3＋CloudFrontを維持して移行し、検証後に本番へ反映する依頼。

## 調査と境界

Git root、CURRENT／AGENTS／TERMINOLOGY／ARCHITECTURE／CODEMAP／TESTING／OPERATIONS、Decision0030、既存React依存、app／workspace／profile controller、Webテストを確認。認証・保存・改訂・再送・プロフィール分離を維持し、表示modelとcallbackでReactへ渡した。既存の多数の未commit差分と並行作業を保持し、commit／pushなし。

## 実装

- views.jsx: AIカード、資料階層／詳細、公開情報、投稿一覧／会話・プロフィールの投稿、タグ／AI発見、統計／費用、プロフィール選択、資料選択、復元差分をReact表示へ分離。
- 投稿は由来＋IDのkeyで既存DOMと本文展開を維持。置換前clear・ログアウトreset・削除済み集計rootのunmountを追加。画像／フォローはNativeRegionで既存の認証・整合性・再試行・世代保護を使う。
- 主要画面とフォームは配布対象HTMLの静的契約をビルド時に抽出しReactで初期化。defaultValue／defaultChecked、SVG、ID、ラベル、ブラウザ復元入力を保持。静的rootは再描画せず、以後の入力・disabled・下書き・保存改訂は既存controllerが所有する。
- build-views.cjs／generate-form-contract.cjs、実HTMLとcontrollerのviews.test.cjs、GET専用のpreview-migration.cjsを追加。既存のReact／React DOM／esbuild／JSDOMとlockfileを再利用し、依存追加なし。
- 共通操作の前段階も合わせて配布。controllerと従来描画fallbackを保持しており、旧コード全面撤去・すべての状態のReact state化はしていない。

## 検証

1. ローカルWeb回帰: 最終194件すべて成功。途中で並行作業の下書き保持と旧テストの不一致を確認し、最新のコード／テストに揃えた。最終ログは/private/tmp/secondbrain-react-rest-complete.log。
2. 本番候補: 最新本番のHTML／controllerに今回の表示差分だけを適用し、views.test.cjsの8件成功。全ID・非制御初期値／reset・フォーム入力・カード操作・資料の検索／階層／許可・checkbox・投稿key／展開・終了時破棄・コピー失敗・文字列の無害化・空表／料金未計算・復元比較を確認。
3. ローカルブラウザ: 架空データ・変更request拒否・CSP外部通信禁止。AIカードは移行前後で文字列・幅・高さ一致。最新候補の編集下書き再開、資料検索、投稿下書きの保持、390CSS pxの横はみ出し0・errorログ0を確認。
4. 本番ブラウザ: 実ログインを利用してAI68人／資料83件／学習425記事／ブログ4件／レター1件、プロフィール往復・編集下書き再開・統計表示を確認。検証用編集は元へ戻した。1440／390CSS pxで横はみ出し0、errorログ0。保存・フォロー実変更・資料取り込み／削除・有料生成・本番ログアウトは実行していない。

実認証・表示の確認と、隔離テストの保存失敗／再試行の確認を区別する。全ブラウザ・全データ操作の完全な受入を意味しない。

## 本番配布

AWS identityとCloudFormationの対象を照合し、S3の現行ファイル・ETagを退避。配布前にapp.js／user-profiles.js／index.html等の並行更新を検出したため、書込前に再取得し、最新の編集／下書き保持を取り込んだ。ローカルの未配布差分全体をコピーせず、最新本番へReact表示の差分だけを構成した。

views.js／browser-ui.js／workspace-modes.js／app.js／workspace.js／user-profiles.js／index.htmlの7件を配布。全ETag事前照合後、既存はIf-Match、新規viewsはIf-None-Matchを指定。互換controllerとbundleを先に、HTMLを最後に配置した。API／Worker／認証／DB／公開config／CSS／配信基盤の設定変更なし。

CloudFront invalidation IERW25JLQ7L17OM6QELCOXJ1T3 はCompleted。S3本体と公開CDNの7ファイルSHA一致を確認。配布前後・候補・manifest・確認画像はCloudBackend/.local/react-migration-release/に保持する。ビルドと所有境界はCloudBackend/web-reading/README.mdを参照。

## 配布SHA-256

- views.js: 826cd67de58b10fd2ba16756ada3ea1157906ab5fe042be3cc7d5b090f4757f4
- browser-ui.js: 22a37e8c93de7d3c873ede9506e8823fe2012e81f5706bfddefdf3e1ab3ec3ca
- workspace-modes.js: 407930d525c52df2604f6ee5a0fd0ce9f598bdf4a09a7ad59cb8b04047dd443d
- app.js: bb663e829722366d5125966f66f5da0f557de863cbdeba388b09c455a85ca0de
- workspace.js: 9872cee5dce7751f695b79c4c3a9d082c9c69eeff6bc49220951d9a2662fa4ec
- user-profiles.js: 425306dd0f31ae4a82b15d02e99baefad56b2936b4cb4bb7e3e71b0eefd3e342
- index.html: 5291fe0c5d4835d67c6c0ba9696a5eaf039dec79bf5c3f64bdaac16edd80def1

## 端末・後片付け

確認用ローカルサーバーを終了し、一時ブラウザタブを閉じた。本番確認タブを結果として残した。iOSビルド／Simulator／XCTestは対象外。テスト端末作成0・削除0、既存Simulator／DerivedDataの削除なし。XCTestDevices容量は今回は調査していない。
