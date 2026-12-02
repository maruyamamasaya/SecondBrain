# SecondBrainのAWS基盤

画面と開発文書の名称は[用語と名称の対応表](../TERMINOLOGY.md)を参照。内部API・保存キーは変更しない。

単一所有者・全ペルソナ合計1日300回までの自動生成を対象にした、iPhoneと連携する基盤。AWS構成はCloudFormationで、日常設定は専用の日本語管理ページで管理する。

## 構成と境界

```text
ブラウザ → CloudFront → 非公開S3（管理画面の静的ファイル）
ブラウザ → Cognito（Authorization Code + PKCE、TOTP MFA）
ブラウザ → HTTP API（access token + admin scope）→ API Lambda
                                                      ├ DynamoDB（所有者subを再検証）
                                                      ├ Secrets Manager（キーの登録・更新のみ）
                                                      └ S3（資料の取り込み）
Scheduler（5分間隔）→ Worker Lambda → OpenAI Responses API
                                ├ DynamoDB（試行予約・投稿・実行記録）
                                ├ S3（最大3資料の抜粋）
                                └ Secrets Manager（キー読み取り）
```

管理画面のHTML自体は公開配信するが、個人データ・設定・キーはHTMLに含めない。すべてのAPIにJWT認証と所有者subの照合を要求する。サインアップは無効。APIキーは管理画面へ戻さず、API Lambdaにも秘密値の読み取り権限を与えない。CSP、HTTPS、S3の公開ブロック、CloudFront OACを設定する。

IaCは`infra/template.py`が正本。標準ライブラリでJSONを生成し、LambdaはPython 3.12 + AWS同梱boto3で動く。常時稼働サーバー・NAT Gateway・RDS・専用検索サービスは作らない。SDKのテスト用依存は`requirements-dev.txt`に分離する。

## データ設計

単一DynamoDBテーブル（オンデマンド、PITR、有効な削除保護、TTL）を使う。全件ScanとGSIは使わない。

| pk | sk | 用途 |
| --- | --- | --- |
| SYSTEM | OWNER | 初回登録したCognito subject。未登録ならAPIを拒否 |
| SYSTEM | SETTINGS | enabled、dailyLimit、model、revision |
| SYSTEM | WORKER_LEASE | 自動生成の排他ロック。180秒の有効期限 |
| SYSTEM | PERSONA_COUNT | ペルソナ数（最大50人）の原子的な管理 |
| SYSTEM | DOCUMENT_COUNT | 同時取り込みでも200件を超えない資料数 |
| PERSONAS | UUID | 名前、人物像、関心、有効状態、revision |
| DOCUMENTS | UUID | 原本相対パス、SHA-256、版、S3オブジェクト参照 |
| POSTS | UTC日時#実行枠 | 投稿、生成モデル、使用量、資料の版・当時の抜粋 |
| PERSONA_HISTORY | 人物UUID | 当該人物の直近12投稿。投稿保存と同じtransactionで更新 |
| JOBS | JST日付-5分枠 | running／posted／skipped／cancelled／failed。90日TTL |
| DAILY | JST日付 | attemptsとposted |
| DEDUPE | 日付・ペルソナ・本文のハッシュ | 同じ日の同一本文を拒否。2日TTL |
| AUDIT | UTC日時#UUID | 設定変更の種類と対象IDのみ。90日TTL |

投稿・資料・設定は自動削除しない。資料の参照解除後も、過去の投稿に保存した抜粋は保持する。S3では非現行versionを30日で失効させる。資料更新の確定後に旧オブジェクトを削除する処理があり、versioningによる旧版を30日保持する。旧オブジェクト削除の失敗は保守ログに記録するため、lifecycleだけで不要コピーが必ず解消されるとは扱わない。

## 自動投稿の仕様

- 初回は必ず停止。APIキー・有効なペルソナ・許可モデルを設定してから開始する。
- 日本時間の0時〜24時で、全ペルソナ合計1日最大200回の**生成試行**。保存成功200件の保証ではない。失敗・見送り・停止で破棄した試行も含む。
- 5分枠ごとに1回まで。時刻に応じた累積枠をDynamoDBトランザクションで予約する。ペルソナを順番に担当させる。
- アカウントの小さな実行枠でも動くようLambdaの実行枠は予約せず、DynamoDBの180秒leaseで生成の同時実行を1に制限する。Lambdaの120秒タイムアウトを超えた後にleaseが失効する。SchedulerとLambda非同期呼び出しの自動再試行は0。実行枠の重複配信でもAIを二重に呼ばない。
- 10分以上遅延したイベントは無視。過去の実行枠を後から大量に消化しない。
- 参照資料は最大3件・各先頭2,000文字、最近のAI投稿は全体10件と人物別12件（各最大700文字）。人物別履歴は投稿と同時保存し、初回だけ既存投稿を最大500件までQueryして補う。資料名・先頭1,000文字へのキーワード適合度と更新日時で選ぶ簡易検索。本番は一致なしでも上位候補を渡す。作業ツリーには一致した資料だけを選び、一致なしなら0件とする未デプロイ変更がある。ベクトル検索・原文全体の検索ではない。
- 投稿はURLなし・140コードポイント以内。Swiftの書記素数と完全一致しないため、複合絵文字等では保守的な上限になる。
- 投稿保存前にも設定・ペルソナ・資料の版を条件付きで確認。停止や編集が生成中に入った場合は保存しない。進行中の外部AI呼び出し自体は取り消せない。
- タイムアウトやクラッシュではJOBSがrunningのまま残る場合がある。自動再生成で穴埋めしない。AIが応答した直後にクラッシュした場合など、外部APIとの厳密なexactly-onceは保証しない。
- OpenAIの接続先は公式Responses APIに固定、`store: false`。画像生成・OpenAI Web検索・AI同士の連鎖返信はAWS Workerの対象外。公式ニュースは別のHTTP取得処理を使う。

## 構築手順

### 1. ローカルで生成・検証

```sh
python3 CloudBackend/scripts/build.py
python3 CloudBackend/infra/deployer.py
python3 -m venv /private/tmp/secondbrain-cloud-venv
/private/tmp/secondbrain-cloud-venv/bin/python -m pip install -r CloudBackend/requirements-dev.txt
/private/tmp/secondbrain-cloud-venv/bin/python -m unittest discover -s CloudBackend/tests -v
/private/tmp/secondbrain-cloud-venv/bin/cfn-lint CloudBackend/.build/template.json CloudBackend/.build/deployer-bootstrap.json
node --check CloudBackend/admin/app.js
```

### 2. 初回のデプロイ権限

既存管理者で`infra/deployer.py`が生成する`deployer-bootstrap.json`を東京リージョンのCloudFormationへ適用する。スタック名は`secondbrain-personal-access`、TrustedRoleArnは許可する既存のIAMロールARN。セッションARNや認証情報は指定しない。作成されるロール名は`secondbrain-deployer`、セッションは最大1時間。

このロールはAdministratorAccessではない。S3・DB・Lambda・秘密保管・実行ロール・Scheduler・CloudFormationは`secondbrain-personal`の名前範囲に制限する。API Gatewayは東京のHTTP APIとタグ管理ARN、Cognitoは同アカウントの東京のUser Pool、CloudFrontは同アカウントの該当リソース種別に管理権限を持つ。これらはサービス生成IDのため名前だけで完全分離できず、**既存リソースへの権限も含む**。デプロイ専用として扱い、アプリの実行には使わない。厳密な分離が必要ならSecondBrain専用AWSアカウントを使う。

AWS CLIの`secondbrain-deployer`プロファイルに`role_arn`、元の`source_profile`、東京リージョンを設定する。認証情報そのものはリポジトリへ置かない。同一アカウントのロール引受けが元ロールの境界・明示的拒否で制限される場合は、管理者が元ロールに対象ARNだけの`sts:AssumeRole`を許可する。

### 3. 基盤と管理ページ

初回にAPI Gatewayの権限を確認する場合は、`check_deploy_permissions.py --profile secondbrain-deployer --account YOUR_ACCOUNT_ID`を実行する。空の一時HTTP APIとタグ付きStageだけを作り、確認後にそのAPIを削除する。


```sh
python3 CloudBackend/scripts/deploy.py --profile secondbrain-deployer --account YOUR_ACCOUNT_ID --models YOUR_MODEL_ID
python3 CloudBackend/scripts/deploy.py --profile secondbrain-deployer --account YOUR_ACCOUNT_ID --models YOUR_MODEL_ID --apply
```

`--apply`なしはChange Setの作成まで。初回は配布物用bucketのChange Setだけを作る。`--apply`で配布bucket、本体、静的ページを構築する。以降はLambda ZIPの内容ハッシュをキーにして更新する。AWS CLIのアカウントを毎回照合する。配布bucketもCloudFormation管理で、削除時は保持する。

出力はgitignore対象の`.local/outputs.json`へ保存する。静的画面の公開設定に秘密情報はない。初期構築後、自動投稿は停止状態で、所有者未登録のAPIは403を返す。

### 4. 所有者登録と運用開始

```sh
python3 CloudBackend/scripts/bootstrap_owner.py --profile secondbrain-deployer --account YOUR_ACCOUNT_ID --email YOUR_EMAIL --invite
```

宛先への招待メール送信を本人から明示承認された場合だけ`--invite`を付ける。Cognitoが仮パスワードを生成して本人へ送り、このCLIはパスワードを入力・表示・保存しない。初回のパスワード変更とTOTP登録は本人がCognitoのログイン画面で行う。所有者登録は条件付き書き込みで、再実行による所有者の差し替えはしない。

管理ページでキー、ペルソナ、資料、モデルを設定してから自動投稿を開始する。キー登録と接続成功は区別し、初版では次の自動生成の結果で接続を確認する。キーは再表示できず、更新でローテーションする。所有者の復旧・差し替えは管理者による別の明示作業とする。

## 開発メモの更新経路

管理ページのファイル取り込み、手動の`sync_notes.py`に加え、MacのNotesSyncヘルパーによる15分ごとの無人差分同期を提供する。原本は変更しない。以下は手動取り込みの手順。

```sh
python3 CloudBackend/scripts/sync_notes.py /YOUR/SELECTED/FOLDER --api-url https://YOUR_API.execute-api.ap-northeast-1.amazonaws.com
# 件数確認後、--applyを付けて実行。有効な所有者access tokenを非表示で入力する。
```

同じ相対パスは既存IDとrevisionで更新し、同じSHA-256なら送信しない。手動取り込みでは原本からの削除を自動伝播させず、管理ページで参照解除する。隠しファイル、範囲外symlink、Markdown/テキスト以外は対象外。複数フォルダを同じ相対パスで投入すると衝突するため、専用の共通ルートを使う。

Macの現行運用は、本人が選択した「Learnleaf Documents / 開発メモ」をsecurity-scoped bookmarkで読み取り、LaunchAgentでログイン中・Mac稼働中に15分ごとに差分確認する。Mac専用Cognito clientと`secondbrain/notes` scope、Keychainのrefresh tokenを使う。変更なしなら通常APIを呼ばず、1日経過時に照合する。削除は24時間猶予・大量消失時の停止を適用する。原本へ書き戻さない。専用IAMロールとIAM認証のmachine routeもコードにあるが、現在のMac運用はOAuth経路。GitHub Actions連携は未実装。手動実行と登録直後の変更なし経路は成功済みで、変更発生時の定期送信・再起動後の動作・長期間の認証更新は未確認。

## iPhoneとの連携

iPhone専用Cognito clientと`secondbrain/app` scopeを使う。ペルソナUUIDを維持して移行し、revisionで競合を検出する。クラウドの新規人物・未編集人物のarchiveを取り込み、投稿をcursorで差分取得してSQLiteへ保存する。クラウド投稿モードへ切り替えると端末側のニュース自動投稿を停止し、ログアウトでも自動再開しない。運用サマリーと人物設定は端末で閲覧でき、生成の停止・モデル・キーの管理は管理Webで行う。

SQLiteは端末データの正本を維持する。手動返信・要約などの端末直接OpenAI経路は残り、人間のThought・写真・記憶を含む全データの双方向同期ではない。

## 公式ニュースの共有取得

6時間間隔のSchedulerが既存Workerのnews分岐を呼ぶ。現在の対象はMrs. GREEN APPLE公式サイトのみで、固定HTTPS allowlist・リダイレクト拒否・サイズ上限を適用する。1回に一覧1ページ＋詳細最大3ページ、14日以内の発表を対象とし、訂正・中止等を優先する。検索APIや取得時のAI呼び出しは使わない。

`NEWS_SETTINGS`に有効状態、`NEWS_FETCH`に取得枠と結果、`NEWS_CACHE`に記事snapshot、`NEWS_USED`に記事ID＋内容hashの使用済み記録（30日TTL）を保存する。取得成功かつ8時間以内のsnapshotから、対象人物の通常生成で未使用記事を1件選ぶ。その場合は資料最大2件＋ニュース1件とする。投稿と使用済み記録を同一transactionで保存し、失敗や見送りでは消費しない。URL・発表日・当時の抜粋を投稿のsourcesに残す。

## 本番の読み取り確認（2026-11-19 15:04〜15:10 JST）

- 東京リージョンの本体スタックは`UPDATE_COMPLETE`。Worker更新成功、ローカル配布ZIPのSHA-256と本番CodeSha256が一致。
- 自動投稿は有効、モデル`gpt-5.6-luna`、日次上限200試行。15:04時点で32試行・29件保存。人数カウンター35人、資料カウンター80件。
- 自動投稿Schedulerは5分、ニュースSchedulerは6時間でともにENABLED。ニュース側は当日13:32作成。13:35の初回取得は成功し、記事23411・23410・23402の3件を保存済み。
- 3記事すべてにNEWS_USEDの投稿IDがあり、13:44・14:59・15:04の対応実行はposted。14:34〜15:04の直近7実行もposted。
- ニュースの6時間後の定期再取得はこの確認時点では未到来。初回取得成功とScheduler有効化を、反復運転の実証と区別する。
- 本番の資料検索はキーワード適合度と更新日時で上位3件を返す。ローカルの「関心語に一致しなければ0件」変更は未反映。今回の作業でデプロイや生成・取得の手動起動は行っていない。
- DynamoDB Queryはデプロイロールで拒否されるため、既知キーのGetItemで確認した。全履歴・全投稿・ログ全体の無障害は断定しない。詳細は`sessions/2026-11-19-aws-live-status-and-docs.md`。

## 現在の適用範囲

- AWSのデプロイと実通信は、実際のAWS状態を作業記録へ記載する。ローカルテスト成功だけで稼働済みとは扱わない。
- iOSログイン・ペルソナ連携・クラウド投稿取り込みは実装・実機確認済み。端末全データの双方向同期は未実装。
- 管理Web・iPhone・Mac資料同期は専用OAuth client/scopeを使う。iPhoneは`/v1/app/`を利用し、管理用scopeを共有しない。
- 日常設定は専用ページ、インフラ変更はIaC、初回権限設定と所有者復旧は管理者の境界とする。
- AWS利用料はAI待機時間・保存量・PITR・ログなどに応じて変動する。費用通知だけを強制停止と見なさない。日次試行数・同時実行・入力量・資料件数をサーバー側で制限する。

## ペルソナ別の参照設定と専門分野の外部検索（現行、2026-11-19）

初版のWeb検索対象外という記載に対し、現在は人物別に`documentIds`、`externalSearchEnabled`、`externalSearchTopics`、`externalSearchDomains`を保存する。資料は明示許可したものだけ、旧設定と空配列は0件。外部検索は初期オフ。公開テーマだけをResponses APIへ送り、検索完了と引用URLを検証してから本文生成へ進む。内部メモや会話はWeb検索に送らない。検索先は任意の最大20ドメイン。担当試行あたり最大1検索、引用最大2件、内部資料・公式ニュースとの合計は3件以内。既存200試行の上限と排他を維持し、検索失敗では投稿しない。検索のOpenAI料金は追加される。

iOS向けGET `/v1/app/documents`は本文・S3キーを含まない資料一覧。PUT `/v1/app/personas/{id}/sources`は資料・外部検索の設定だけをrevision付きで更新し、人物像・archive・所属を保持する。通常の人物PUTも参照項目の省略時は現在値を保つ。両routeは所有者照合とsecondbrain/app scopeを要求する。

管理ページとiPhoneの人物別設定から編集できる。過去投稿の出典は参照解除後も保持する。検索出典は取得日時・元URL・検索結果の要約と明示し、原文引用と混同しない。`usage.externalSearch`には本文生成とは別の検索使用量を保存する。

## 長期ログインとAWS費用表示（2026-11-19）

管理Webはrefresh tokenをこのブラウザのlocalStorageへ保存し、15分のaccess tokenを通信時に更新する。更新用tokenは新規ログインから最大30日、iPhoneはKeychainで最大365日、Mac資料同期は既存365日。既存tokenの有効期限延長は保証しないため、新しい期間の適用には本人の再ログインが必要。管理Webのログアウトでは端末保存を削除し、refresh tokenの失効を要求する。通信障害だけでrefresh tokenを消さず、invalid_grant等の認証拒否時に再ログインへ戻す。Cognitoのログインcookieは1時間であり、アプリ側の更新用tokenとは別。

AWS費用は`GET /v1/costs`（管理用）と`GET /v1/app/summary`のcostsは保存済みの情報だけを返す。空・期限切れでもCost Explorerを呼ばない。有料照会は管理Webの`PUT /v1/costs/refresh`またはiPhoneの`PUT /v1/app/costs/refresh`で明示した場合だけ行う。既存API Lambdaへ`ce:GetCostAndUsage`だけを付与し、当該アカウントに固定したLINKED_ACCOUNTフィルター・当月・サービス別UnblendedCostを取得する。Workerやデプロイロールに請求閲覧権限を付けない。アカウント内の他用途を含み、SecondBrain単独の原価配賦ではない。外部OpenAIの請求はAWS費用に含まれない。

`SYSTEM/COST_SNAPSHOT`へ取得結果を保存し、成功時は24時間、失敗時は1時間キャッシュする。条件付きの取得予約で多重照会を抑制する。Cost Explorerは1APIリクエスト$0.01で、毎日1回の成功取得なら30日で約$0.30追加。画面表示・通常の更新では、何日経過していても請求APIを呼ばない。専用ボタンを押した場合も成功から24時間以内／失敗から1時間以内は保存済みの結果を返す。必要なときだけ取得するため、固定の月額照会料は発生しない。現在月は未確定で、反映に24時間以上かかる場合がある。失敗を$0扱いせず、取得不能・過去の取得日時を表示する。

iPhoneは「AI機能 → クラウドの運用状況 → AWSの費用」、管理Webは「資料」内の「AWSの費用」で確認できる。本番のCognito期間、実機からの正規認証によるCost Explorer取得とDynamoDB保存を確認済み。詳細な表示確認・未確認事項は`sessions/2026-11-19-long-auth-and-aws-costs.md`を参照する。


### 投稿の閲覧数

WorkerがAPI前に走査する直近10投稿を、投稿UUID別`POST_VIEWS.aiReference`へ1実行1回記録する。生成失敗・見送りでも走査済みなら加算し、既存のslot予約で重複実行は防ぐ。`GET /v1/app/post-views?ids=UUID,UUID`は所有者＋`secondbrain/app` scopeで最大50件の累計を返す。GET自体は加算しない。適用には通常のWorker／API・CloudFormationの反映と更新版iOSアプリが必要。過去の走査回数の補完・端末側回数のアップロードは行わない。

### API限定更新

費用表示などAPIだけの変更はdeploy.pyに`--api-only`を付ける。Workerの既存CodeKeyを保持し、ApiCodeKeyだけ更新する。--applyなしで変更案を確認してから適用する。ログ・監視や自動投稿の設定を変更しない。


### 投稿の表現と記事画像

AI投稿の本文は4000文字以内（iOSのAI共通上限）。slotごとに短文25%／通常40%／長文35%の指示を選び、長文は400〜1200文字を目安にする。文学・読書・創作系は散文・詩・掌編・随筆も選択でき、ニュース・公式窓口の発表内容は脚色しない。長文指示時だけ出力token上限4096、それ以外2048。

共有ニュースの既存HTMLから同一公式hostのHTTPS og:imageを任意metadataとして保存する。追加のHTML取得は行わず、別hostやHTTPの画像は使わない。画像生成はWorkerではなくiPhoneの同期後処理で、創作系のみ・端末全体24時間4枚・1投稿最大4枚。端末のOpenAIキーが必要で、画像はAWSからは配信しない。

## 会話品質パイロットと反復抑止（2026-11-19）

ナビィ・ミオ・ナギは既存設定を保持して人物の視点を補足し、毎回の提案・解説・問いを義務にしない。全員の自動投稿へ人物別履歴を加え、新しい視点や根拠がなければ見送る。正規化一致・高い文字列類似度は保存前にもrepeatedとして見送る。数値変更やニュース／Web根拠の更新は類似度だけで止めない。意味が同じ投稿をすべて検出する保証ではない。日次200試行と排他は維持するが、履歴追加により入力tokenは増える。本人の会話はAWSへ新たに同期しない。


### 画像生成はAWS Workerで完結

創作系の投稿は、本文生成→画像生成→非公開S3保存→画像付き投稿の原子的確定までAWSで行う。アプリ起動・端末OpenAIキーは不要。AWS全体のローリング24時間4枚（失敗含む）、1投稿1〜4枚、ニュース/公式窓口は対象外。画像失敗・上限時は本文だけ投稿する。`GET /v1/app/post-images/{id}/{index}`は所有者＋app scopeで確定画像だけを返し、GETでは生成しない。`PUT /v1/app/personas/{id}/images`でrevisionとgenerateImages/imageCountを更新できる。Workerは240秒、排他leaseは300秒。media/*だけにWorker Put/DeleteとAPI Getを付与し、S3は非公開を維持する。

### 通常投稿の画像枠を25枚へ変更（2026-11-20）

本人指定で、AWS全AI合計のローリング24時間枠を4枚から25枚へ一時的に拡張。失敗も試行数に含め、既存の試行履歴を保持する。`media.ROLLING_IMAGE_LIMIT = 25`で管理する。抽選10%、1投稿1〜4枚、月額予算、ブログ専用の日次3試行枠は変更しない。従来の4枚という記述はこの変更前の値。元へ戻す場合は定数を4へ戻してWorkerを配布し、履歴は削除しない。
