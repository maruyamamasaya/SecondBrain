# 単一所有者のAWS基盤・専用管理ページ

## 要求と境界

SecondBrainを本人1人で利用し、AIの呟きを全体で1日約200件自動生成するAWS基盤をIaCで構築する。日常のAPIキー・ペルソナ・資料・稼働状態は専用Webで管理する。AIトークン費用は予算評価の対象外。Project Contextは追加調査後MATCH。

既存の未コミットiOS変更は維持し、実装を`CloudBackend/`へ独立追加。iOSの既存SQLite、Keychain、iCloud資料、生成経路は切り替えない。秘密情報・所有者メール・AWS認証情報は記録しない。

## 追加内容

- CloudFormation生成コードと再現可能なLambda ZIP、デプロイ・所有者登録・手動資料取り込みのCLI。
- Cognito Code＋PKCE、TOTP必須、scopeと所有者subの二重確認。
- DynamoDBオンデマンド／PITR／削除保護、非公開S3、Secrets Manager、HTTP API、Lambda、Scheduler、CloudFront。
- 日本語の管理画面。APIキーは書き込み専用で再表示しない。初回は自動投稿停止。
- JSTの累積実行枠・日次200試行・重複防止・180秒lease。生成の並行実行を防ぎ、失敗・見送りも上限に含む。自動再試行はしない。
- 最大50資料の簡易検索と版・抜粋の保存。無人の資料同期、iOSクラウド連携、既存ペルソナの自動移行は未実装。
- ADR 0015、API概要、配置・運用・検証文書を更新。

## 構築時の判断と復旧

- ユーザー指定の既存uploaderにはCloudFormation権限がなかった。本人がブラウザで管理者ログインし、作成内容の承認後、専用デプロイロールをCloudFormationで作成した。既存認証元から一時ロールを引き受けるCLIプロファイルを追加。新規の長期アクセスキーは作成していない。
- Secretの自動生成名が許可範囲から外れたため、Secret名をIaCで明示。初回失敗の管理記録だけを本人承認後に削除し、実在していたユーザープールを削除せずimportした。台帳のDELETE_SKIPPEDだけでは実在を判断できず、S3とDBはこの時点では実体がなかった。
- Lambdaの予約同時実行がアカウントの未予約枠下限に抵触した。枠予約を取り除き、DynamoDB leaseで排他する方式へ変更。作成済みのS3・DB・Secretを、既存スタックへ削除せずimportした。
- API Stageへの管理タグ付与で権限不足。API GatewayのTagResourceというエラー名は、文書化されたIAM actionと一致しない。HTTPメソッド列挙＋`/tags/*`でも実AWSで拒否されたため、AWS標準方式の`apigateway:*`をHTTP API・タグ管理ARNに限定した。一時APIのタグ付きStageを作成・読み取りして成功を確認し、その一時APIだけを削除した。デプロイロールの正本へ反映した。
- 構築中のMFA未適用状態を実設定で確認し、import元の状態を正確に表現した上で、本体更新で必須MFAを適用した。

## 検証

- Moto＋実際のboto3およびCLI境界の25テスト成功。所有者拒否、キー非返却、revision競合、資料・ペルソナの原子的上限、投稿・日次計数の同時保存、停止／資料削除中の生成、重複実行、lease競合・解放、JST日付境界、OpenAIへのstore:falseを含む。
- cfn-lintで本体・デプロイロールのテンプレートが成功。JavaScript構文検証とPython compileall、文書のdiff whitespace確認が成功。
- iOSのビルド・Simulator・実機操作は実施せず、テスト端末の作成・削除は0件。

## 実AWSの最終確認

- 東京リージョンの本体・配布用・権限用スタックを構築し、管理ページを配置済み。管理ページは https://d21p2t01zzan3k.cloudfront.net/index.html 。
- 本人の明示承認後、Cognitoが生成する仮パスワードの招待を送信し、所有者subを登録。本人がパスワード変更と認証アプリ登録を操作し、ログイン後の管理画面を確認した。ユーザープールの実設定はMFA必須／ソフトウェアトークン有効。個別ユーザーのMFA設定一覧はAPI応答に含まれず、再ログイン時の追加認証は別途未検証。
- 管理画面で停止状態・日次200件の設定を保存し、成功通知と監査履歴を確認。DynamoDBの整合読み取りでもenabled=false、dailyLimit=200、revision=1を確認した。
- 実HTTPSで管理ページ、CSP/HSTS、未認証401、許可originのOPTIONS、異なるoriginへのCORS不許可、配布S3への直接アクセス403を確認。初回CORSの401を修正し、認証不要のOPTIONSはデータ処理前に204を返す。
- API Gatewayはrate 5／burst 20。管理画面と資料同期CLIは連続アップロードを間隔制御する。
- APIキーは未登録で、ペルソナ・資料・投稿は空。外部AIの実通信と200件の日次稼働は未検証。iOS接続・無人の資料同期・既存データ移行は未実装。
- EC2、RDS、NAT Gateway、常駐検索サーバー、予約／プロビジョンド同時実行は作成していない。費用上限の強制停止やAWS Budgets通知は未実装。
