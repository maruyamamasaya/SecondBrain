# 長期ログインとAWS費用のスマホ確認

## 要求・境界

所有者のログインを長く維持し、外部AI APIを除いたAWS費用を確認し、スマホからも閲覧可能にする。Git root・CURRENT・実装と運用／検証文書を確認しProject ContextはMATCH。既存の多数の未コミット変更を保持。

## 調査

- 管理Webはaccess token15分だけをsessionStorageへ保存し、refresh tokenを捨てていた。Cognitoの更新期限もWeb1日、iPhone30日だった。Macは365日。
- デプロイ用ロールのCost Explorer照会はIAM拒否。source_profileの請求照会はアカウント未照合との自動承認レビュー拒否があったため、STSで認証元も同じ対象アカウントと照合した。再照会もIAM拒否。既存認証元／デプロイロールの請求権限は拡張しなかった。

## 実装・適用

- 管理Webにauth.jsを追加。refresh tokenをlocalStorageへ保存し、期限切れ時に通信で更新。並列更新を共有し、通信障害では保持、invalid_grant等では削除。ログアウトは保存削除とCognito revoke。更新中のログアウトから認証を復活させない。
- 管理Webのrefresh tokenは30日、iPhoneは365日へ延長。access tokenは15分のまま。新しい期間は本人の再ログインで適用する。MFA必須と用途別scopeは維持。
- API Lambdaだけにce:GetCostAndUsageを付与。固定LINKED_ACCOUNT・当月・サービス別UnblendedCostを取得し、DynamoDBのSYSTEM/COST_SNAPSHOTへ保存。所有者認証済みの管理GET /v1/costsとapp summaryで返す。AWSアカウント全体で他用途を含み、外部AI請求は含まない。アプリ単独の原価とは扱わない。
- 成功24時間、失敗1時間のキャッシュと条件付き取得予約でCE照会を抑える。CEは1リクエスト$0.01、毎日成功取得なら月約$0.30。取得失敗を$0として表示せず、前回日時と取得不能を表示。
- スマホのクラウド運用状況と管理Webの資料画面に、当月額・サービス内訳・取得時刻・対象範囲・反映遅延を追加。
- Change Setの全変更がModify／Replacement=Falseで、DB削除・置換がないことを確認し適用。UPDATE_COMPLETE、管理Web配置・CloudFront invalidation成功。新規常駐サービスやSchedulerなし。自動投稿設定・日次上限は維持。
- 本番Cognito describeでWeb30日・iPhone365日・access15分を照合。

## 実費・実機確認

Vesperaの接続識別子を確認し、既存署名・DerivedDataを再利用して実機向けbuild成功。既存アプリへ上書き、通常起動成功。端末の既存ログインを保持し、ミラーリングからAI機能→クラウドの運用状況を開いた。

15:44 JSTに実機の正規app認証→API→Cost Explorer→DynamoDB snapshot保存が成功。11月の当月UnblendedCostは丸め表示で$0.0000、内訳はS3等の微小額と調整を含み、集計はほぼゼロ。現在月はEstimated=trueであり、今日構築した基盤の反映遅延があるため月額無料や将来の費用不変は断定しない。今回のCE照会料も反映前の可能性がある。請求明細の詳細や認証情報は文書へ転記しない。

実機画面で自動投稿の更新・35人・資料80件・ニュース取得成功を確認。費用欄へのスクロール時にミラーリングが一時停止し、再開・接続を試してもタイムアウトしたため、費用欄そのものの実表示は未確認。Webの新ログイン→refresh実通信と長期間経過後の維持も未検証。初回費用取得と保存はAWSから読み戻して確認済み。ほぼゼロの際のマイナスゼロを丸める表示修正後もbuild・上書きを実施。

## 検証・文書

- Moto等によるバックエンド55テスト成功。キャッシュ・失敗・decimal集計・月境界・ページ超過拒否・IAM分離を含む。
- Web認証3テスト成功。PATH先頭のNode16は--test非対応のため、既存/opt/homebrew/bin/nodeを使用。
- cfn-lint、JavaScript構文、Python compile、git diff --check成功。
- 本番の公開管理ページ・CSP/HSTS・未認証拒否・CORS・S3非公開をverify_public.pyで再確認成功。
- README／CURRENT／ARCHITECTURE／CODEMAP／OPERATIONS／TESTING／OpenAPIを更新。ADR0017に長期token保管と費用scopeの判断を記録。
- Simulator・XCTestは使わず、テスト端末作成・削除0件。XCTestDevices残容量は12KB。DerivedData削除なし。

最終表示修正版の上書きは成功。上書き後のCLI起動はiPhoneのロックにより拒否された。初版での通常起動・正規費用取得は確認済みだが、最終修正版の起動と費用欄の画面確認は本人のロック解除後に残る。

## ロック解除後の再確認依頼

本人のロック解除申告後に確認を再開。Vesperaへの通常起動は端末側からLockedで拒否された。iPhoneミラーリングは接続を試し、アプリ再起動後も接続タイムアウト。費用欄の目視確認は引き続き未完了。アプリ・AWS・データ・認証の変更や再ビルドは行わず、本人にVesperaの実機画面での通常起動を依頼する。

## 費用欄の実表示確認完了

本人が実機でクラウド画面を開いた後、ミラーリング接続に成功。AWSの費用に$0.0000 USD、2026-11・アカウント全体／外部AI除外、取得11月19日15:44、反映遅延と24時間キャッシュの説明が表示された。サービス別の内訳を展開し、S3 $0.0003、Data Transferの微小調整、Lambda等の各行が画面内で表示されることを確認。これで最終表示修正版の起動・費用欄・内訳・取得日時の実機確認は完了。画面の数値は15:44のキャッシュ値で、新規の請求照会は行っていない。コード変更・再ビルド・Simulator実行なし。

## Cognito・ログ・監視の範囲説明

本人の質問に対して現行IaCとサービス実装を照合。CognitoとLambdaのCloudWatch Logs（14日保持）、DynamoDBの実行／変更履歴（90日TTL）、スマホの手動取得による運用表示は実装済み。プロジェクトIaCにはCloudWatch Alarm／独自Dashboard／SNS障害通知／AWS Budgetsは定義されていない。アカウント全体の別管理リソースの有無は今回照会していない。新規サービス追加・設定変更・ビルド・テストなし。
