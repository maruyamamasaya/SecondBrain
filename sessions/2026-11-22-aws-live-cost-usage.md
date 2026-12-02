# AWS本番の費用・実利用量

## 対象と結論

本人の「AWSの方を見てほしい」に従い、AWS請求・AWS Budgets・Lambda・DynamoDB・S3・CloudFront・ログを本番読取で確認。SecondBrainとしてMATCH、Git rootとCURRENT確認。2026-11-22 JST、構成／IAM／予算／データ変更なし、有料生成なし。ローカル文書だけ更新。今回の月額50 USDというアプリ内AI生成予算と、AWS Budgetsの月額64 USDを区別する。

現在の利用量と課金計上にAWS費用の暴走兆候はない。ただしAWS Budgetsは通知のみで自動停止なし。公開配信／APIのアクセス急増、保存データ増加に対する請求総額の保証はない。

## 最新請求

Cost Explorer `GetCostAndUsage` を同一AWSアカウントに絞り、SERVICEとRECORD_TYPEで取得。UTC 2026-11-01 inclusive〜2026-11-22 exclusive、Estimated=true。アカウント全体でありSecondBrain専用のタグ別原価ではない。

- Usage合計: 0.9864139383 USD。
- Credit合計: -0.9864161474 USD。
- 税0、相殺後 -0.0000022091 USD（丸めると約0 USD）。負数の微差を利益や恒久無料と扱わない。
- 内訳Usage: CloudTrail 0.70768、S3 0.1415427802、DynamoDB 0.0840549755、Secrets Manager 0.0358078544、Cost Explorer 0.01、API Gateway 0.00724335、Amplify 0.0000846741、Lambda 0.0000003041 USD。他の計上サービスは0。
- UsageはCredit適用前の計上額であり、無料枠等をすべて除外した定価試算ではない。取得直後の照会費用や未反映利用は含まれない。Cost Explorer更新は少なくとも24時間ごとで、24時間以上遅れる項目もあり得る。最新請求データが当分の実利用を全部含むとは断定しない。
- 他プロジェクトを含むアカウント全体の費用なので、CloudTrail等をSecondBrain起因と断定しない。

## AWS Budgets

既存サインインprofileで参照可能。配布profileのAccessDeniedはIAM変更せず解消。

- `aws-validation-monthly-cost`: COST、月額64 USD、CostFiltersなし。計算済ActualSpend 0 USD、ForecastedSpend 0.289 USD（AWS側の算出値であり将来保証ではない）。
- ACTUAL、GREATER_THAN、ABSOLUTE_VALUEで7／32／64 USDの通知、すべて状態OK。
- 7／32／64 USDの各通知にEMAIL購読1件を確認。アドレスは取得・記録しない。登録状態の確認であり実メール到達試験は行わない。
- Budget Actionsは空配列。通知はAWS全体の自動停止ではない。
- 別予算`diagram-library-s3-monthly`は1 USD（別用途、SecondBrainの上限と扱わない）。
- アプリ内AI生成予算50 USD・OFFとは別制度。AWS請求予算がないという以前の未確認事項を今回確認済みにした。

## 直近24時間の本番メトリクス

CloudWatchの対象リソースに絞った集計。データ点がない区間を実測0と断定しない。

| 対象 | 確認値 |
| --- | --- |
| Worker | 404実行、Errors 0、Throttles 0、最大同時実行2 |
| API | 5,920実行、Errors 0、Throttles 0、最大同時実行8 |
| Worker Duration | 合計1,668,630.27 ms、1実行平均約4.13秒 |
| API Duration | 合計600,790.76 ms、1実行平均約0.101秒 |
| DynamoDB消費 | Read 106,658.5、Write 24,794 capacity units（件数・料金にそのまま換算しない） |
| DynamoDB保存 | 約2.14MB、2,013項目、PAY_PER_REQUEST、明示的OnDemandThroughput上限なし |
| CloudFront | 1,434リクエスト、39,902,587 bytes配信、5xx 0 |
| 資料用S3 | 最新日次4,573,051 bytes、152 objects |
| Web用S3 | 最新日次2,693,472 bytes、129 objects |
| Lambdaログ | Worker 206,891 bytes、API 706,087 bytes、両方14日保持 |

S3の日次メトリクスは11/21の最新取得点で、現時点の全versionを列挙・合計した値ではない。バケット全消去／version一覧走査なし。CloudFrontには4xxがあり、時間区間別平均の最大47.13%。今回の費用規模は小さいが、アクセス元／404等の原因は未調査。4xx率の時間平均を合算して全期間率と呼ばない。

## ソース・設定との照合

- Workerの定期起動は通常5分・公開フィード15分・ニュース6時間・ブログ9〜23時毎時・週次日曜20時。24時間404実行は定期起動の概数403回＋週次／手動等に近い規模で、無制限に再実行する様子は見えない。個別イベントの厳密な対応までは未照合。
- Scheduler／非同期Lambdaの再試行0、Worker240秒／API25秒、256MB、ログ14日。通常のAI生成は共通leaseで重複抑止。
- 人数増加と独立した日次生成枠があり、人数を増やしただけで全員200回ずつ生成する実装ではない。
- 公開情報更新は生成停止より前に動く。生成OFFでもAWS利用は止まらないが、現状は小さい。
- DynamoDBオンデマンド、PITRあり、S3非現行version30日掃除。現行の投稿画像・資料・保存容量は増加し得る。
- CloudFront TTL 0と公開静的配信、API5req/sは月額上限ではない。キャッシュを有効にする場合は更新反映／認証／既存URLを検証して設計する必要があり、今回は変更なし。
- Lambda予約同時実行上限未設定。稼働メトリクスではWorker最大2、API最大8で、高い同時実行は観測されていない。
- 新YouTube担当は公開RSS・最大12チャンネル・timeout3秒・本文600KB上限・候補1件。本文AI／画像／有料Web検索を使わない。通常のAWS実行・読書きは残る。

## 調査方法と制限

secondbrain-deployerにはCE／CloudWatch／Budgets参照権限なし。既存の同一アカウントsignin profileに正規の読取権限があり、それを利用した。権限追加・ロール変更・秘密値読取は行わない。Cost Explorerの成功取得は1回、失敗は配布profileの1回。CloudWatch等は限定したリソースの集計のみ、ログ本文・利用者データ・通知先アドレスは出力しない。コードの変更なしのため一括テストは再実行しない。

## 根拠

- AWS実データ: Cost Explorer、AWS Budgets、CloudWatch、DescribeTable。中間JSONは`/private/tmp/secondbrain-aws-live-{cost,metrics,usage,resources}.json`。
- https://docs.aws.amazon.com/cost-management/latest/userguide/ce-what-is.html
- https://docs.aws.amazon.com/cost-management/latest/userguide/bcm-lite-view-budget.html
