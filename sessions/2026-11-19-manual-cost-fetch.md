# AWS費用を必要時だけ取得

## 要求・境界

所有者の費用最小化の希望に従い、費用の自動照会をやめ、ログ・監視は最小限の現状を維持する。Git root／CURRENT／コード配置・検証・運用文書を確認してMATCH。既存の未コミット変更を保持する。

## 実装

- costs.snapshotは既定でDynamoDBの保存済み情報を読むだけ。未取得・期限切れでもCost Explorerを呼ばず、未取得はnotFetchedとして$0と区別する。
- 管理Web PUT /v1/costs/refresh、app scopeのPUT /v1/app/costs/refreshだけが明示取得。GET /v1/costsとapp summaryは受動読み取り。
- 専用ボタンと取得日時、通常表示では照会しない説明をiPhone／Webへ追加。成功24時間・失敗1時間の再利用と排他取得は維持する。手動操作でもこの時間内は有料再照会しない。
- Worker、Scheduler、ログ保持、監視資源、IAM、DB資源、認証設定、投稿設定は変更しない。

## 配布の絞り込み

最初の共有配布キー方式ではWorker・Scheduler等も変更案に含まれ、広い本番変更が明示承認されていないとの自動承認レビュー拒否。適用されていない。安全な代替としてApiCodeKeyとdeploy.py --api-onlyを追加し、既存WorkerのCodeKeyを保持した。

改めて確認した最終Change SetはApiFunction Modify、AppCostRefresh Add、Integration Modifyだけで、置換なし。Worker・Schedule・NewsSchedule・ScheduleRole・ログ・監視・権限・データ資源の差分がないことを確認してから、狭い変更案の実行が承認された。UPDATE_COMPLETEと本番API CodeSha256／配布ZIPの一致を確認。管理Webの変更2ファイルを配置し、CloudFront invalidationを実行した。

## 検証・端末

- バックエンド58件成功。受動GET／summaryは空・期限切れでも照会0回、明示PUTだけ照会、時間内は共有キャッシュ、scope／別所有者拒否を含む。テスト追加時のヘルパー引数とIaC route挿入位置の誤りは修正して再実行成功。
- cfn-lint、JS構文、git diff --check成功。
- Vesperaの接続識別子を再確認し、既存署名・DerivedDataで実機build成功、既存アプリへの上書き成功。ミラーリングは本人がiPhoneを使用中と表示したため操作を続けず、手動ボタンの実画面は未確認。追加のAI生成・ニュース取得・実Cost Explorer照会なし。
- Simulator・XCTestは実行せず、テスト端末作成・削除0件。XCTestDevices残容量12KB。DerivedData削除なし。

README／CURRENT／ARCHITECTURE／OPERATIONS／TESTING／OpenAPIを更新。ADR0017には後続判断を追記し、初期の24時間自動取得方式と区別した。
