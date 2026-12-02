# 公開資料の探索API

ユーザーの「ニュースフィード以外にも検索にたけたAPIをいくつか」と「実装からAWS反映まで」に対応。SecondBrainの資料取得・分野別中間管理APIとしてMATCH。Git root、CURRENT、用語、CODEMAP、TESTING、OPERATIONS、既存の指示と検索経路を確認。作業前から多数の変更あり、今回の対象だけを編集する。

NDL SRU、Crossref、日本語Wikipediaのテーマ検索を追加。既存OpenAI Web検索を含め4種を使い分ける。新規3種はAPIキー・追加契約不要で、公開テーマのみ送信する。固定endpoint、転送禁止、100文字、6秒、1MB、5候補、6時間cache、失敗15分、同時取得120秒lease、TTL7日。記事本文・論文要旨・書籍本文は取得しない。古い資料の発見と新着・一次資料を区別し、発行日時を取得日時から作らない。

ミオ専用管理ツールと所有者adminの分野APIに接続。毎時分析で資料不足時の探索を案内し、必要時だけ既存上限内で担当指示を作る。publicQuery付き指示は共有フィードがあっても検索し、科学技術ではCrossref、他分野ではNDLを併用。既存Web検索の有効設定・許可host・予算・usage・日次試行数・フォロー・排他・投稿保存条件・既紹介抑制は保持する。通常巡回の共有cache優先は変更しない。

検証: ローカル関連49件成功。Macから実接続し3先とも各5件を取得。NDL「民藝」は工芸運動の文献、Crossref「animation production」は制作関連書誌、Wikipedia「アニメーション」は背景項目を取得。公開検索の成功は新着発見や投稿完了を意味しない。

AWS配布候補は最新本番ZIPから3ファイルだけ変更。APIにだけ存在しない過去の観測ログ差分は混入させない。本番適用と検証結果は追記する。Xcode／Simulator不使用、テスト端末の作成・削除0、XCTestDevices容量未計測。

## AWS反映と実接続確認

API候補118件成功。Worker候補は117件成功、`test_admin_follow_uses_same_state_as_iphone`の1件だけ失敗。変更前Workerの`service`を先にimportして同じ400応答を再現し、今回の変更による失敗でないことを確認した。API候補はこのテストも成功。配布3ファイル以外は元ZIPと一致することを検査。

変更セット`source-exploration-bf85cfe6ab7a`を本人のAWS反映依頼に基づいて実行。両LambdaのCodeだけを直接変更し、他リソースの差分はARN依存のDynamic再評価であることを検査。EXECUTE_COMPLETE／UPDATE_COMPLETE、API／WorkerともActive／Successful・候補ZIP SHA一致。

配布用roleにはInvokeFunctionがなく実行確認不可。既存検証profileへの切替は自動レビューがアカウント未確認として一度拒否したため、STSの読み取りで配布先と同じアカウントの本人管理者であることを確認。確認根拠を添えた実行は承認された。IAM・認証設定は変更していない。

21:56 JSTに反映済みAPI Lambdaを所有者claims付きIAM Invokeで確認。NDL「民藝」、Crossref「animation production」、Wikipedia「アニメーション」が各state=completed・5件。再実行はcached=true・同一結果。iPhone向け`GET /v1/app/mio/tools`に探索ツール、`GET /v1/domains`に3先の一覧を確認。Gateway経由の実JWT通信とiPhone画面操作は今回未実施。実有料AI呼出し0、検証による投稿作成0。自然な毎時報告での探索利用・担当による投稿完了は未確認。証跡は`CloudBackend/.local/source-exploration-release/`（秘密値を含むAWS出力は文書・コミットへ転記しない）。

公式仕様: [NDL](https://ndlsearch.ndl.go.jp/help/api)、[Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api)、[MediaWiki検索](https://www.mediawiki.org/wiki/API:Search)。追加の契約・API keyは不要。
