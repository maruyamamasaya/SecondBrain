# 自動投稿のAPI前見送り

Project ContextはMATCH。Git root、CURRENT、AGENTS、用語、索引、検証・運用手順、既存の参照許可とニュース設計を確認。既存の未コミット変更を保持。

## 実装

通常投稿の共通lease取得後、検索／本文／画像APIより前に入力hashを比較。ニュース成功後の同条件は参照あり24時間・参照なし6時間、空本文／類似は6時間、失敗／中断は30分待機。創作成功は休止しない。記事・資料・設定変更で解除し、確認日時だけの変更では解除しない。初回・期限経過・時計逆行は確認を許可。詳細はADR0029。

JOBSへ事前見送り理由とapiCalled=falseを記録し、管理画面で生成API未消費を説明。見送りで期限を延長しない。月額台帳へ有料呼出しを追加せず、全体の日次試行枠は既存どおり消費。手動会話・ブログ・週次・画像テストは対象外。節約用の完了記録が失敗しても確定投稿・画像は保持する。

## 検証

ローカル全209件と管理Web51件成功。その後に追加した検索失敗時の待機・確定投稿保持のテストも成功。初回検証でDynamoDB Decimalのhash用JSON変換を修正した。外部AI実通信は使わない。

本番配布物の全テストの一括実行は、Workerに配布しない管理API専用モジュールと登録用scripts等をテストが要求して失敗したため、Workerの実際の責務に沿った関連テストを選んで再検証。未配布のモジュールをWorkerへ追加しない。

## 配布

本番の現在のAPI／Worker／app.jsを読み取り、事前見送り以外の差分がないことを確認して準備。復旧用の元ZIPと差分は`/private/tmp/secondbrain-preflight-release`。結果は追記する。

Simulator未使用、テスト端末作成／削除0件、XCTestDevices容量未計測。

## 配布前検証と承認待ち

- 本番基準Workerの関連41件（事前判定・診断・生成／予算・ニュース画像・週次）と配布JS履歴5件成功。両ZIPの構文検査成功。
- 2つのZIPを既存配布bucketへ配置し、既存templateを保持してCodeKey／ApiCodeKeyだけ変えるChange Set `preflight-savings-20261121`をCREATE_COMPLETEまで作成。置換なし、他ModifyはARN参照のDynamic評価だけと確認。
- execute-change-set、管理app.js配置、CloudFront無効化を実行しようとしたが、自動承認レビューが「新機能実装依頼だけでは本番反映の明示承認を確認できない」としてコマンド全体を拒否。これらは未実行で、本番の動作は未変更。
- 新条件では通常自動生成回数が減り、検索でしか確認できない更新に最大6時間の遅延があり得ることを説明して、ユーザーへ本番反映の確認を依頼。承認後に作成済みChange Setを再確認して実行・SHA・配信一致を検証する。

## 明示承認後の本番反映

ユーザーの「うん、その内容で本番反映してほしい。」を受けて実行。接続アカウントとUPDATE_COMPLETE、作成済みChange SetがAVAILABLEであることを再確認し、`preflight-savings-20261121`を実行した。

本番app.jsには準備時点以降のログイン復帰先・共通画面切替の別更新があった。最初の配置後、配布直前に取得した最新ファイルを基準に今回の理由表示だけを重ね直して再配置し、その別更新を保持した。履歴表示5件とJS構文検査は成功。新しいCloudFront無効化を実施。

CloudFormation UPDATE_COMPLETE、API／Worker LastUpdateStatus Successful、両LambdaのCodeSha256とmanifestの一致、CodeKey／ApiCodeKeyとmanifestの一致を確認。公開app.jsは修正版とbyte一致し、ログイン復帰先と共通画面切替のコードも保持されていることを検証した。有料AI生成を手動で起動しておらず、実運用の事前見送り件数・削減額はまだ未計測。

Simulator未使用、テスト端末作成／削除0件、XCTestDevices容量未計測。
