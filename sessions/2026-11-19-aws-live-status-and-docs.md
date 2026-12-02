# 実AWSの稼働確認と現行文書の更新

## 要求と境界

AWSの実稼働・ニュース取得を確認し、古い文書を現状へ合わせる。Git root確認済み、Project ContextはMATCH。既存の未コミット変更を保持し、AWS設定変更・手動生成・ニュース再取得・デプロイは行わない。

## 確認結果（2026-11-19 15:04〜15:10 JST）

- 既存デプロイprofileで対象アカウントと東京リージョンのsecondbrain-personalを照合。本体UPDATE_COMPLETE、最終更新13:32。WorkerのLastUpdateStatusはSuccessful。
- WorkerのCodeSha256とCloudBackend/.build/lambda.zipのSHA-256が一致。配布ZIPでは資料選択は関心語適合度・更新日時で上位3件を選び、一致なしでも候補を返す。ローカルdomain.pyの「関心語に一致しなければ0件」は未反映。
- SETTINGSはenabled=true、dailyLimit=200、model=gpt-5.6-luna。DAILY/2026-11-19は15:04時点でattempts=32、posted=29。差分3件の理由は今回全件調査していない。
- PERSONA_COUNT=35、DOCUMENT_COUNT=80。カウンター値の確認であり、今回人物全件の内容再照合はしていない。
- 自動投稿SchedulerはENABLED、rate(5 minutes)。ニュースSchedulerはENABLED、rate(6 hours)、当日13:32:55 JST作成。作成後6時間の定期再取得は確認時点では未到来。初回取得の起動元は以前の作業記録で管理ページの手動操作と確認されている。
- NEWS_SETTINGSはenabled=true。NEWS_FETCHは13:35:08 JST、state=ok、itemCount=3。NEWS_CACHEは13:35:12 JST保存。
- 記事23411（Honda新CM）、23410（カラオケコラボ）、23402（Mステ出演見合わせ）の3件を保存済み。発表日は順に11/19、11/19、11/18。
- 3記事すべてにNEWS_USEDの投稿IDあり。対応するJOBSの13:44、14:59、15:04はposted。14:34〜15:04の直近7実行もすべてposted。以前の作業記録では最初のニュース投稿のiPhone本文・公式参照も確認済み。今回はiPhone UIを再検証していない。

## 確認方法と制約

ネットワーク制約による初回接続失敗は、承認されたsandbox外の読み取りで解消。CloudFormation describe-stacks、Scheduler get-schedule、Lambda get-function-configuration、DynamoDB GetItemを使用。Secrets Managerの秘密値、認証token、資料本文、投稿本文は出力していない。

デプロイロールのDynamoDB QueryはAccessDenied。IAMを拡張せず、既知キーのGetItemで設定・日次・ニュース・実行枠を確認した。存在しないJOBSの空応答で一度集計スクリプトのJSON decodeが失敗したため、対象実行枠を限定して再確認した。AWS側の障害ではない。全履歴・全ログの無障害、継続的な6時間再取得、現在の請求額は断定しない。

## 文書更新

CloudBackend/README.md、ARCHITECTURE.md、OPERATIONS.md、CURRENT.md、CODEMAP.md、README.md、AGENTS.mdの外部サービス概要を更新。旧iOS未接続／無人同期未実装の説明を訂正し、現在の部分同期・権限分離・資料上限200件・ニュースの取得と利用・本番と未デプロイ変更の差を明示。ADR0015には初版の判断を残し、後続実装の注記を追加。過去sessionの当時の未確認事項は履歴として保持する。

## 検証

文書差分と旧記載の検索、git diff --checkを実施。コード・インフラ変更なしのためbuild／テストは実行しない。Simulator・XCTestは使わず、テスト端末作成・削除0件、XCTestDevices容量未計測。
