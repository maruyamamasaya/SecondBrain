# 本番予算・iPhone・AWSの費用確認と一括テスト

## 依頼と境界

「実行」は一括テストという明示を受領。SecondBrainとしてMATCH。費用調査の後にBackend、Web、Core、指定SimulatorのUI全件を開始。本番は読取のみ。設定変更・デプロイ・実AI生成・秘密値取得なし。

## 本番月額予算

2026-11-22 JSTのDynamoDB ConsistentReadで確認。

- SYSTEM/MONTHLY_BUDGET: enabled=false、limitUsd=50.00、warningPercent=80、revision=4。50 USDは現在の停止上限として機能していない。
- SYSTEM/SETTINGS: enabled=true、dailyLimit=200、model=gpt-5.6-luna。
- MONTHLY_SPEND/2026-11: spentNanoUsd=1,384,502,280（概算1.38450228 USD）、unknownCalls=0、baselineUnpriced=1、baselineIncomplete=false、pendingIdなし。導入前未計算1件、端末利用、AWS基盤、税等は含まれない。請求額ではない。
- AWS費用キャッシュ: 11月21日22:49 JST取得、11月22日exclusiveまで。USD -0.0000021780、estimated=true、アカウント全体。負数・クレジット等が混じり得る集計であり、SecondBrainの原価ゼロや今後の無料を証明しない。有料Cost Explorerの追加取得はしていない。
- 本番Worker/APIのmonthly_budget.pyとmedia.pyはローカルと完全一致。service.pyは両方差分あり、Tracker構築とbudget.callは存在。Worker workspace.pyは一致、API側は差分あり。ローカル全体が配布済みとは判定しない。
- AWS Budgets参照はbudgets:ViewBudget権限不足。存在・通知先・閾値は未確認。権限追加はしていない。

## iPhone

ThoughtStore初期化はcloudPostingMode=true、旧ニュース自動投稿=false、AI同士の自動会話=false。通常経路で旧自動投稿がAWSと二重稼働する状態ではない。実機導入済みbinaryと保存keyの有無は今回未照合。

AIレターはlettersEnabled初期true、起動・同期・背景機会に端末直接OpenAIを利用し得る。直近48時間の本人投稿・参照ニュース・フォロー・Keychain keyが条件。SQLiteのreserveLetterAttemptで保存領域ごとに24時間3試行まで、成功レターが24時間内にあれば停止。同一ニュースの予約重複も拒否。@アカウント別DB・複数端末では枠も分かれるため、全端末合計3試行ではない。

手動会話・返信・要約・ナレッジ等の直接生成はAWS月次台帳を経由しない。入出力制限はあるが端末全体の月額金額停止はない。手動操作の増加、プロフィール／端末数の増加、漏えいkeyの他所からの利用はサーバー月額予算では止められない。Gemini互換経路もAWS予算の対象外。

## AWSの増加経路

- 自動投稿の試行枠、手動会話の日次200試行、通常画像25枚/24時間、ブログ画像3試行/日が別枠。画像合計25枚という保証ではない。
- 月額制限ONでも実行中1回分は超過し得る。予算は使用済み概算を見て次の呼出を止める方式で、最大料金の先取り予約ではない。
- 共通leaseとScheduler/Lambda再試行0は重複生成増加を抑える。検索はmax_tool_calls=1。回数制限は金額制限ではない。
- 定期起動は通常5分、公開フィード15分、ニュース6時間、ブログ9〜23時毎時、週次日曜20時。31日換算で約12,497起動＋週次4〜5起動。スキップもAWSの実行・読取コストは残る。
- 公開フィード／ニュース更新は生成全体OFFより前に処理される。生成停止は基盤停止ではない。
- CloudFrontのTTLは0、静的Webは未ログインでも取得可能。公開アクセスの増加がCloudFront転送・S3 GETに波及し得る。APIの5req/sも継続アクセスでは31日約1,339万reqとなり、月額上限とは異なる。
- DynamoDBはオンデマンド、PITRあり。S3は非現行versionを30日で掃除するが現行の投稿画像・資料等の保存容量は増え得る。ログ14日保持は抑制策。高価な常時稼働NAT/RDSは当該IaCにない。
- 全体請求を即時停止する上限は確認できない。AWS予算通知は遅延があり、通知のみをハードキャップと扱わない。OpenAIのproject monthly budgetもsoft threshold。

公式根拠: https://docs.aws.amazon.com/cost-management/latest/userguide/bcm-lite-view-budget.html 、https://help.openai.com/en/articles/9186755-managing-your-work-in-platform-with-projects

## 一括検証

- Core: 267件／36 suites成功。
- Web: 初回112件中110成功、ヘッダーのテストが末尾の無関係な一括割当handlerまで評価して2件失敗。テストの抽出終端をhandler直前に限定し、境界assertを追加。再実行113件全成功（作業中の追加テストも含む）。製品の挙動変更なし。
- IaC: template生成、cfn-lint成功。
- Backend: 221件中218成功・3失敗。人物上限は現在のdomain.MAX_PERSONAS=100に対し、3テストが64人を上限と仮定。test_persona_limit_uses_atomic_counter、test_full_catalog_stops_before_creating_persona、test_sixty_four_person_restore_boundary。上限拡張の意図を独断で変更せず、失敗を記録。
- 本番CloudFormationとLambda照合: TTL 0、定期Schedule全5種ENABLED、Worker/APIのReservedConcurrentExecutionsは実設定も未設定。
- UI: 指定UDID EB3A49ED-6553-4D7E-B933-387951643EAB、並列禁止／worker1／destination1で全件終了。41件中28成功・10失敗・3スキップ、852.8秒、xcodebuild exit65。アプリとUI test runnerのbuildは成功。実機専用2件等のskipは成功へ数えない。
- 開始前／終了後XCTestDevicesはUUIDフォルダ0、.DS_Storeのみ12KB。新規作成／削除したテスト端末0／0。既存Simulatorデータ削除なし。終了時にxcodebuild／xctest／Simulator.appの関連プロセスなし。

## 現時点のUI観測

AIレター受信箱と通知の専用2テストは成功。メンション入口、保存済み投稿、テーマ、API設定、旧AI編集／旧端末自動投稿、写真タイムラインの追加スクロールで失敗を観測。入口の追従漏れと実不具合を未切分けのまま成功へ変更しない。UI実行ログは`/private/tmp/secondbrain-cost-audit-ios.log`。

## 判断

現時点の計測済みサーバー生成額に膨大な支出は見えないが、費用が膨らむ可能性は残る。最大の即時確認事項は本番月額制限OFF。ONへの変更は依頼が設定確認のため今回は行わない。端末直接生成の共通予算化、公開配信のアクセス対策／キャッシュ、AWS予算通知の確認が別途必要。

## UI失敗一覧

- Test Case '-[AiTextAppUITests.ThoughtFlowUITests testAIPostReturnsHomeAndPreservesProfileNavigation]' failed (8.757 seconds).
- Test Case '-[AiTextAppUITests.ThoughtFlowUITests testBookmarkCanBeSavedAndRemovedFromSavedPosts]' failed (23.550 seconds).
- Test Case '-[AiTextAppUITests.ThoughtFlowUITests testFourThemesAcrossThreeTabsAndPersistence]' failed (16.179 seconds).
- Test Case '-[AiTextAppUITests.ThoughtFlowUITests testOpenAIKeySettingsThroughAIServiceConnections]' failed (12.757 seconds).
- Test Case '-[AiTextAppUITests.ThoughtFlowUITests testPersonaBuiltInSkillsCanBeToggledAndPersisted]' failed (9.635 seconds).
- Test Case '-[AiTextAppUITests.ThoughtFlowUITests testPersonaPublishesAutomaticallyAfterOptInAndAppResume]' failed (14.329 seconds).
- Test Case '-[AiTextAppUITests.ThoughtFlowUITests testPersonaSaveExplainsMissingInputAndAllowsICloudWithoutLegacyPath]' failed (9.423 seconds).
- Test Case '-[AiTextAppUITests.ThoughtFlowUITests testPhotoTimelineScrollsAcrossPagesAndKeepsTextCopy]' failed (111.554 seconds).
- Test Case '-[AiTextAppUITests.ThoughtFlowUITests testSearchOpensResultAndNavigatesToThoughtDetail]' failed (32.473 seconds).
- Test Case '-[AiTextAppUITests.ThoughtFlowUITests testThreeTabsAndMentionsHistoryNavigation]' failed (9.571 seconds).

検索詳細テストも失敗。残件の原因調査・仕様照合・修正後の該当回帰が必要で、一括検証成功や全QA完了とはしない。
