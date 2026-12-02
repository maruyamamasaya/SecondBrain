## 無料公開資料APIの10アカウント（2026-11-24）

- `CloudBackend/src/open_data.py`: 固定APIのリクエスト、作品解説／論文要旨／統計等の正規化、公式画像URLと出典・credit・利用条件の対応。
- `CloudBackend/scripts/register_open_data_personas.py`: 安定UUIDの10人、各APIの担当境界、共通文章指示、e-Statの休止設定。
- `CloudBackend/tests/test_open_data.py`: 担当隔離、9取得先のparser、画像と出典の保持、50件超のcache取得、休止、原子的登録。
- `artifacts/persona-open-data-20261124/`: SF Symbolsによる専用アイコンと再生成script。

# Code Map

用語・旧名と内部名称の対応は[`TERMINOLOGY.md`](TERMINOLOGY.md)を参照。型名・パス・保存形式は既存の名前を維持する。

## 文化・新刊・音楽・研究API（2026-11-23）

- `CloudBackend/src/knowledge_discovery.py`：固定公開API、出版年月／要旨等の正規化、資料URL単位の紹介済み判定。
- `CloudBackend/scripts/register_api_discovery_personas.py`：4人の役割・日本語指示・安定UUID・抽象アイコン登録。
- `CloudBackend/tests/test_knowledge_discovery.py`：新刊期間・日付精度・取得失敗・担当分離・重複・OpenAI生成と出典保存。
- `artifacts/persona-api-discovery-20261123/`：アイコン原本・JPEG・最終生成プロンプト。

## 公開情報・担当人物（2026-11-20）

- `CloudBackend/src/public_feed_sources.json` — AWSへ配布する24配信先、カテゴリ、許可host、取得間隔・有効期間。
- `CloudBackend/src/public_feeds.py` — 上限付き共有取得、RSS/Atom/RDF/公式JSON解析、キャッシュ状態、人物別の短い関連参照選択。
- `CloudBackend/src/service.py` — 管理API・専用Workerイベント・通常投稿での有料検索より先のキャッシュ参照。
- `CloudBackend/scripts/register_public_personas.py` — 安定UUIDの担当10人を条件付きtransactionで追加。既存人物を保持し人数上限50を検証。
- `CloudBackend/tests/test_public_feeds.py` / `test_admin_public_feeds.cjs` — 上限・期限・安全なリンク・共有・担当範囲・追加の冪等性・表示。


## AI設定の閲覧・フォロー（2026-11-20）

- `AiTextApp/App/CloudSettingsView.swift`: サーバー設定の閲覧、資料設定の閲覧、共通`CloudPersonaFollowButton`（一覧用のコンパクト表示とプロフィール表示）。
- `AiTextApp/App/CloudConnection.swift`: 新クライアントからの人物設定更新を拒否し、フォロー操作を許可。一覧・プロフィールでサーバー確認済みのフォロー状態を共有し、ログアウト時に破棄。
- `AiTextApp/App/ThoughtStore.swift`: AWSを正本とする取得のみの人物設定同期。
- `CloudBackend/src/service.py`: フォローGET／PUT、生成担当者の絞り込み、保存時の条件確認。`CloudBackend/tests/test_backend.py`に解除・再フォロー・未登録・権限・生成中解除の検証。


機能から主要コードへ到達するための索引です。

現行コードだけを対象とします。Apps / Tools Hubの実装は保持し、タブと管理画面への入口を非表示にしています。

## Application Entry / UI

- `AiTextApp/App/AiTextApp.swift` — SwiftUIエントリーポイント、UIテスト用composition。
- `AiTextApp/App/AppTheme.swift` — Primitive／Semantic／Theme／Effect token、4テーマ、UserDefaults永続化、Reduce Motion対応background、共通Surface、テーマ選択Preview。
- `AiTextApp/App/ThoughtAnalyticsView.swift` — ローカル分析のサマリーと日別／曜日／時間帯／タグ／Continuation表示。
- `AiTextApp/App/DailySummaryView.swift` — 生成済みサマリーの閲覧専用一覧／詳細、日本語表記の月カレンダー、日別件数／継続件数、構造化Summary、Human限定の送信前プレビュー、要約済み過去日の安全な再生成、その日のjournal Draft生成。独立した日本語表記の日記カレンダーと日別詳細では、同期済みGitHub日記のMarkdownを見出し・箇条書き・引用として読みやすく表示する。
- `AiTextApp/App/WeeklyReviewView.swift` — 過去12完了週の一覧、週間サマリーの送信前確認／生成／再生成、保存内容表示、次週プラン候補の編集・確定UI。
- `AiTextApp/App/TimelineView.swift` — `MainTabView`（ホーム／AIレター／AIブログ／プロフィール／設定の5タブ）、各タブの独立`NavigationStack`。ホーム右上から開く専用検索ページで本文・投稿者・返信条件を組み合わせ、投稿Composer・追加読込・投稿詳細・会話履歴・返信／Continuation・削除へ進む。プロフィール内のメンション／返信履歴、設定内のAI設定・記憶・接続・資料・通知・外観・共有／バックアップ、設定 → 旧機能の振り返りを保持する。AI一覧と手動依頼は設定から開く。
- `AiTextApp/App/TimelineView.swift`内`AIProviderSettingsView`／各Provider設定View — GeminiのFirebase設定検出、OpenAIの端末限定Keychain API key管理、Claude未対応表示と、色・文言を併用した設定状態一覧。
- `AiTextApp/App/TimelineView.swift`内`ProfileEditorView`／`PersonaIcon` — デフォルト人間の表示名、写真選択・縮小、丸型アイコン表示。
- `AiTextApp/App/TimelineView.swift`内`PersonaManagementView`／`AIPersonaEditorView` — 複数AIペルソナの一覧、追加、編集、無効化。
- `AiTextApp/App/TimelineView.swift`内`AIPersonaManagementView`／`ActorProfileView` — AI一覧からプロフィールを開き、サーバーの表示内容と設定を確認する導線。現行iPhoneでは設定を編集しない。AIプロフィールにはGitHubの参照資料のローカル準備状態、GET接続確認、成功時の緑ライトと最終確認日時を表示する。
- `AiTextApp/App/TimelineView.swift`内`AIPostRequestView`／`AIPostPreviewView` — AI機能で投稿者AIを選択して依頼を入力し、送信先・依頼・資料件数と展開式の送信全文を確認して明示送信する導線。
- `AiTextApp/App/TimelineView.swift`内`AIReplyRequestView`／`AIReplyPreviewView` — メンション付き投稿へのAI返信依頼、対象・送信先・送信全文の確認、明示送信、投稿詳細の返信表示。
- `AiTextApp/App/ThoughtStore.swift` — Timeline投稿・30件単位の追加読込境界、本文検索／タグ／Review／History／Continuation／Apps catalog UI stateとCoreの接続。
- `AiTextApp/App/ShareSheet.swift` — Exportファイルを標準Share Sheetへ渡すbridge。
- `AiTextApp/App/ExternalBackupManager.swift` — security-scoped bookmark、外部backup／復元の背景実行、進捗・再入拒否、確認manifestを固定した復元準備のUI state。
- `AiTextApp/App/FolderPicker.swift` — iOS標準Filesフォルダpicker bridge。
- `AiTextApp/App/GeminiReviewSummaryClient.swift` — Firebase／App Check bootstrap、Firebase AI Logic transport、通常起動用client factory。
- `AiTextApp/App/OpenAIReviewSummaryClient.swift` — 個人所有端末限定のOpenAI直接client、`ThisDeviceOnly` Keychain、Responses APIの`reasoning.effort`／`max_output_tokens`、response／token usage、HTTP error変換。
- `AiTextApp/App/ExternalBrainManager.swift` — 単一GitHub Repository設定、Keychain token、read-only GitHub API、同期状態。
- `AiTextApp/App/ExternalBrainManager.swift` — read用remoteと分離したGitHub Draft writer、`drafts/`へのnew-file-only保存、Read／Write Drafts capability表示。
- `AiTextApp/App/TimelineView.swift`内`KnowledgeManagementView`／`KnowledgeDraftReviewView` — Draft一覧・検索・filter、Review編集、Approve／Reject、Promote確認、正式ナレッジ一覧・詳細。
- `AiTextApp/App/TimelineView.swift`内`KnowledgeQualityView`／`KnowledgeCompareView` — 手動Quality解析、候補一覧、比較、Dismiss、Merge Draft、Archive／Supersede、ナレッジ利用状況。
- `AiTextApp/AiTextApp.entitlements` — Release App Attestのproduction environment entitlement。
- `AiTextApp.xcodeproj` — iPhone app、UI Testとshared scheme。

Search: `@main|TimelineView|ThoughtStore|confirmationDialog`

## 投稿 Domain

- `ThoughtCore/SecondBrainApp.swift` — Apps / Tools共通model、Native／Web／Local Web／External種別、分離したlaunch target、URL／scheme／local host／sort order validation、Repository protocol、固定UUIDとversionを持つDefault Catalog v2、分離したPreview／test fixture。

- `ThoughtCore/Thought.swift` — 原文、Persona、AIペルソナ設定・詳細項目・設定JSON、AI投稿／AI返信preview・生成use case、typed Reply Contextと取得repository境界、メンションmodel。
- `ThoughtCore/ThoughtDraft.swift` — 140文字、trim、validation。
- `ThoughtCore/ThoughtTimeline.swift` — 投稿、降順表示、初回30件とkeyset cursorによる追加読込、soft delete use case。
- `ThoughtCore/ThoughtRelation.swift` — Relationモデル、repository／原子的Continuation境界、History取得use case。
- `ThoughtCore/ThoughtTag.swift` — タグmodel、正規化規則、付与結果、repository／transaction境界。
- `ThoughtCore/ThoughtAnalytics.swift` — typed分析model、30日Calendar境界、分析Repository／Use Case。

Search: `ThoughtDraft|post|delete|deletedAt`

## Persistence

- `ThoughtCore/ThoughtRepository.swift` — CRUD・Timeline page・本文検索・通常の日付範囲query・日次サマリー専用`fetchHumanThoughts(from:to:)`境界、Review期間計算、テスト用メモリ実装。
- 投稿添付写真: `TimelineView.swift` の `NewThoughtComposerView`／`ThoughtPhotoView` → `ThoughtStore.post(photoJPEG:)` → `SQLiteThoughtRepository` の `thought_photos`。
- `ThoughtCore/SQLiteThoughtRepository.swift` — SQLite schema v32、作成日時＋UUIDのkeyset Timeline page、Persona／投稿者／AI設定・Provider・生成来歴／メンション／AI返信Relation、Daily／Weekly SummaryとWeekly Plan、独立Apps catalog CRUD、Default Catalogのmissing-only seed／適用履歴、ナレッジ Review／Quality／usage、実カラム照合migration、各種query、旧JSON migration／2世代backup。
- `ThoughtCore/ReviewSummary.swift` — AI要約model、immutable送信preview、通信／transport／保存protocol、中央provider／model設定、用途別`AIGenerationProfile`、typed service error、対象準備／鮮度検証／生成・保存use case、Mock client。
- `ThoughtCore/DailySummary.swift` — Human限定のv3 prompt、確定Humanタグ・時間帯・Human Relation、stale対応preview、準備／生成use case。既存v1／v2 modelの互換decodeは維持し、新規生成ではAI本文・`aiInteractions`を扱わない。
- `ThoughtCore/WeeklyReview.swift` — 月曜〜日曜の週境界、Human限定週間Summary、次週Plan、用途別prompt／preview／生成use case、確定前Planを保存しないrepository境界。
- `ThoughtCore/ReviewSummaryExporter.swift` — 旧期間要約の互換コード。現在のUIからは利用せず、既存データを壊さないため保持する。
- `ThoughtCore/ThoughtExporter.swift` — Repository経由のMarkdown／JSON生成。
- `ThoughtCore/ExternalBackup.swift` — manifest、外部2世代backup、作成のprocess内直列化、検証、世代切替失敗の退避保全、pending復元／rollbackと未確認残留時の停止。
- `AiTextApp/App/LocalKnowledgeLibrary.swift` — フォルダのアクセス許可、iCloud／ファイルの差分読み込み、背景FTS検索・検索preview・原文取得とrefresh世代照合。
- `ThoughtCore/ExternalBrain.swift` — Persona別設定、AGENT.md／front matter parser、heading chunk、manifest差分cache、SQLite FTS5、route優先retrieval、AI Reply／Persona Post共通のprompt用provenance。
- `ThoughtCore/ExternalBrain.swift` — ナレッジ下書き source／type（意思決定・ナレッジ・メモリ・プロジェクトメモ・日記）／Markdown／safe slug、Draft生成prompt・use case、関連資料FTS検索、日記を過去の記憶として扱う取得時ルール、write protocol。
- `ThoughtCore/ExternalBrain.swift` — Review状態遷移、provenance、KnowledgeDocument、安全な正式path、Draft／ナレッジ repositoryとlifecycle event境界。
- `ThoughtCore/ExternalBrain.swift` — ナレッジ status、Quality Candidate、正規化重複／類似／stale analyzer、Merge provenance、usage tracking境界。

Search: `ThoughtRepository|ThoughtRelationRepository|createContinuation|SQLiteThoughtRepository|ExternalBackupService|RestoreCoordinator|legacy_json_v1`

## AI API Usage Analytics v1

- `ThoughtCore/AIAPIUsage.swift` — Usage metadata、Feature／Status／Error分類、記録・分析repository境界、共通Recorder、ローカル集計。
- `ThoughtCore/SQLiteThoughtRepository.swift` — schema v14内の`ai_api_usage`保存・期間query、ナレッジ lifecycle／Quality／retrieval usage保存。
- `AiTextApp/App/AIAPIUsageAnalyticsView.swift` — AI機能タブから開く期間別Dashboard。
- `ThoughtCoreTests/AIAPIUsageTests.swift` — 記録、集計、privacy、failure isolation。

## Tests

- `ThoughtCoreTests/SecondBrainAppTests.swift` — App validation、Default Catalog固定UUID／順序／お気に入り／Study fragment／Study App URL、v1→v2追加seed、missing-only seed／編集保持／削除後非再生成、URL query／fragment round-trip、SQLite CRUD、既存投稿を保持するschema v20→v22／v21→v22 migration。

- `ThoughtCoreTests/ThoughtTimelineTests.swift` — 投稿境界、Unicode、SQL順序、30件単位のページングと同一日時cursor、削除、本文検索、タグ・v4 migration、再読込、Export、Review期間・順序・件数。
- `ThoughtCoreTests/ExternalBrainTests.swift` — AGENT parser、path traversal、front matter、heading chunk、draft除外、SHA差分同期／削除／offline cache、Persona route、最大件数、0件、prompt境界。
- `ThoughtCoreTests/ExternalBrainTests.swift` — ナレッジ下書き全type／source、front matter、安全なslug・path、生成prompt、最大3件のローカルFTS関連検索、生成後のRetrieval除外。
- `AiTextApp/App/ExternalBrainManager.swift` — 共有GitHub repository設定、Keychain PAT、既存Contents API client、read-only接続確認、capability／接続エラー分類。
- `AiTextApp/App/TimelineView.swift` — Settings内GitHub Repository編集、Token置換・削除、Repository変更警告、接続結果・保存path・参照資料状態表示。
- `AiTextAppUITests/ThoughtFlowUITests.swift` — 投稿、削除、検索、タグ追加・Timeline表示・絞り込み・Detail遷移、Continuation、History、Reviewの主要UI flow。
- `Package.swift` — `swift test`用manifest。

## 日記・振り返りの簡単保存

- `ThoughtCore/ExternalBrain.swift`内`ReflectionSave` — 対象境界、UUID付き固定path、active Markdown、SHA更新／再送判定、保存先識別。
- `AiTextApp/App/ExternalBrainManager.swift`内`GitHubReflectionWriter`／`saveReflection` — Contents GET＋SHA条件付きPUTと即時cache反映。
- `ThoughtStore.saveReflection`／`reflectionDraft`／`journalEntries` — 端末先行保存、失敗後保持、生成済みSummaryの編集版、日記の端末・cache統合。
- `TimelineView.swift`内`ReflectionEditorView`／`SavedReflectionSection` — 共通の確認・編集・保存画面と保存済み本文。
- `DailySummaryView.swift`／`WeeklyReviewView.swift` — 生成後の編集画面遷移、既存サマリー保存、日記作成・編集・送信待ち。

## 操作結果・エラーログ・重複候補

- `ThoughtCore/ExternalBrain.swift` — OperationErrorCategory／Record／Logの分類・永続化・200件保持、JournalDuplicateDetection。
- `ThoughtStore` — エラー通知と診断記録、完了通知、日記の重複件数・同期間の振り返り記録件数。
- `TimelineView.swift` — OperationFeedbackModifier、設定から開くOperationErrorLogView、日記追加・保存前確認、生成／保存完了表示。


## 本人の記憶

- AiTextApp/App/TimelineView.swiftのPersonalMemoryListView／PersonalMemoryEditorView — 本人が確認した記憶の管理、共有先、元投稿へのリンク。
- ThoughtCore/ExternalBrain.swiftのPersonalMemory — 専用の記憶の識別、確認状態・共有先による取得、AI送信用の出所付き抜粋。
- AiTextApp/App/LocalKnowledgeLibrary.swift — 読み込み済みファイル一覧と検索の試行。


## 一覧描画とスキル

- TimelineView.swiftのThoughtPhotoCache／SelectableThoughtText — 写真の背景デコード・キャッシュと、内容が変化したときだけの文字組み更新。
- ThoughtStoreのtimelineMetadata／applyTimelineMetadata — ホーム更新・追加ページ・検索の付随情報の背景取得と反映。
- Thought.swiftのAIPersonaSkill — 6種類のアプリ定義スキルと共通の生成指示。
- SQLiteThoughtRepositoryのskills_json — ペルソナ別スキル設定の永続化とv26→v27移行。

## AWS基盤・専用管理ページ・iOS連携

- `CloudBackend/infra/template.py` — CloudFormationの正本。DynamoDB、S3、Cognito、HTTP API、Lambda、Scheduler、CloudFront。
- `CloudBackend/infra/deployer.py` — 初回の専用デプロイロールのCloudFormation。
- `CloudBackend/src/domain.py` — 入力上限、JST日次枠、資料の簡易検索、生成結果の検証。
- `CloudBackend/src/service.py` — 所有者認証、設定・キー・資料の管理API、排他lease付き自動投稿。
- `CloudBackend/admin/` — 日本語の静的管理ページとPKCEログイン。
- `CloudBackend/scripts/` — build／deploy、初回所有者登録、開発メモの手動差分取り込み、初回失敗時の保持リソース取り込み。
- `CloudBackend/tests/test_backend.py` — AWSをMotoで置き換えるAPI・トランザクション・自動生成テスト。
- `CloudBackend/openapi.json`／`CloudBackend/README.md` — 初版APIの概要と運用・未実装境界。

## Macペルソナ管理

- `PersonaStudio/Sources/PersonaStudio/PersonaStudioApp.swift` — SwiftUIの一覧・プロフィール・アイコン・生成指示・資料参照の編集画面。
- `PersonaStudio/Sources/PersonaStudio/PersonaDocument.swift` — ペルソナJSONの読み込み・編集モデル・保存時のCore検証。

## iPhoneのクラウド運用サマリー

- `AiTextApp/App/CloudSettingsView.swift` — 稼働・日次件数・モデル・登録状況・実行結果・端末同期日時、AWS上の人物設定の読み取り画面。
- `AiTextApp/App/CloudConnection.swift` — Cognito接続と運用snapshotのdecode／日時表示。
- `CloudBackend/src/service.py`内`app_route` — `GET /v1/app/summary`の許可項目だけを返す集計。
- `CloudBackend/tests/test_backend.py` — 空状態、生成後の集計、秘密情報の除外、所有者／scope境界と書き込み拒否。

## 公式窓口と共有ニュース

- `CloudBackend/src/persona_members.json` — 固定UUID・既存アイコン・人物像を維持した個人9人の移行用資産。旧集合無効化エントリを含めない。
- `CloudBackend/src/service.py` — 集合3人の公式窓口化・9人追加の原子的移行、6時間枠のニュース取得排他、鮮度・使用済み判定と投稿の原子的確定。
- `CloudBackend/src/news.py` — 公式URL allowlist、転送拒否、サイズ／件数制限、メタ情報・発表日の解析と訂正告知の優先。
- `CloudBackend/tests/test_news.py` — URL境界、サイズを制限する取得先、ページ数・新着／訂正選択・日付検証。

- `TimelineView.swift`内`ReplySourceView` — クラウド参照は生成時snapshotとして表示し、公式ニュースの許可済みURLを公式ページへのリンクにする。iCloud原文読込と分離する。

## ワークスペースの共通UI

- `AppTheme.swift`の`WorkspacePanel`／`WorkspaceHeading`／`WorkspaceLinkLabel`／`WorkspaceMetric`／`WorkspaceStatus` — 静止した輪郭・意味色・文字階層を持つコンソール部品。標準テーマと既存3テーマに対応する。
- `TimelineView.swift`の`AIFeaturesView` — 人数・運用への直接遷移と、投稿依頼・記憶・ナレッジ・設定を分けたダッシュボード。
- `CloudSettingsView.swift` — 運用カード、試行上限の進捗、実行結果、詳細の折りたたみ、同期操作と接続管理。

## 人物別の資料と外部検索

- `AiTextApp/App/CloudSettingsView.swift`内`CloudPersonaSourcesView` — AWS資料の許可リスト・専門検索設定の読込と保存。
- `ThoughtCore/ExternalBrain.swift`内`PersonaExternalBrainConfiguration.documentPaths`と`ExternalBrainIndex.searchRelated` — 会話用iCloud資料をFTSのLIMIT前に限定。
- `CloudBackend/src/domain.py`内`source_settings`、`service.py`内`search_specialty`／`search_references` — AWS参照許可・公開テーマだけの検索・引用検証と保存。

## フィード・返信の表示

- `TimelineView.swift`の`ThoughtRow` — フラットな共通投稿行。アバター・名前／時刻・本文・返信操作・区切り線。本文選択・写真キャッシュを維持。
- `ThoughtDetailView`の`safeAreaInset`／`humanReplyComposer` — 会話詳細の下部返信欄、返信先、focus・閉じる・既存送信処理。
- `timelineFilterStatus` — 検索・投稿者指定・全返信表示中だけ表示条件を提示。

## 長期認証・AWS費用

- `CloudBackend/admin/auth.js` — Web refresh tokenの保存・自動更新・失効、更新中ログアウトの競合防止。
- `CloudBackend/src/costs.py` — 当月AWS費用の取得、アカウント固定、サービス別集計、共有キャッシュ。
- `CloudBackend/tests/test_costs.py`／`test_admin_auth.cjs` — 費用キャッシュ・失敗・月境界・権限と、Web認証更新の検証。
- `CloudSettingsView`／`CloudOperationalSummary.Costs` — iPhoneの当月費用・内訳・取得日時表示。

## ブックマーク・AIレター

- `ThoughtCore/ThoughtRepository.swift` — `ThoughtBookmarkRepository`、Memory実装、`AILetter`・`AIInterestSummary`・`AILetterRepository`・48時間境界と適合検証の`AILetterPolicy`。
- `ThoughtCore/SQLiteThoughtRepository.swift` — schema v28、ブックマーク、独立レターと既読、関心サマリー、判定予約の永続化。
- `ThoughtStore.loadBookmarks`／`toggleBookmark`／`checkRelevantLetters` — 保存state、直近本人発言と公式ニュースの照合・通知。
- `TimelineView.swift`内`SavedThoughtsView`／`AILettersView`／`AILetterDetailView` — 保存一覧・専用受信箱・レター閲覧。
- `AiTextApp.swift`内`AILetterNotificationDelegate` — 新着ローカル通知・通知IDのレター詳細への遷移。`--ui-testing-letters`は独立SQLiteの受信箱fixture。


## 投稿別の閲覧数

- `ThoughtRepository.swift`の`ThoughtViewKind`／`ThoughtViewCounts`／`ThoughtViewRepository` — 合計・内訳と収集処理単位の記録境界。
- `SQLiteThoughtRepository.swift` — schema v29、`thought_views`、`thought_cloud_views`、重複除外・クラウド累計の最大値保存。
- `ThoughtStore.recordHumanView`／`recordViews` — 人の30秒抑制、AI参照・学習の計測、クラウド値の同期。
- `TimelineView.swift`の`ThoughtRow` — 画面内の700ms表示、目アイコンと内訳。
- `CloudBackend/src/service.py`の`worker`／`app_route` — 過去投稿走査の加算と最大50件の読み取りAPI。
- `ThoughtCoreTests/ThoughtViewTests.swift` — v28移行、内訳、再オープン、削除済み除外、再送、累計の非減少。

- `ThoughtRow`の`replyOrigin_` — 返信元の投稿者・@ID・原文プレビューから、選択中の返信を含む会話へ移動する。`ThoughtDetailView.showsAncestors`は初期展開し、元投稿・後続返信をたどる。

## 本人宛てAI返信通知

- `ThoughtCore/ThoughtRelation.swift`内`AIReplyNotificationPayload` — 本文を含めない通知識別子・payloadの検証と本人宛て判定。
- `ThoughtStore.notifyAIReplyIfNeeded`／`consumePendingReplyNotification` — 保存後の通知・送信済み台帳・保存された会話の再検証・遷移要求。
- `AiTextApp.swift`内通知delegate／`MainTabView`／`TimelineView.openReplyNotificationConversation` — 通知タップを保留し、起動・復帰時にホームの対象会話へ移動する。
- `--ui-testing-reply-notification` — 独立Memoryと保存済み返信を使う通知タップ起点の起動fixture。

- `ThoughtStore.consumePendingLetterNotification`／`AILettersView.openNotifiedLetter` — 通知IDを保持し、起動/復帰時に指定レター本文へ直接移動する。`--ui-testing-letter-notification`は複数レターで通知先を検証する独立SQLite fixture。


## 創作画像・4枚ギャラリー

- `Thought.swift`の`AIPersonaCreativePolicy`／`AIPersonaSpeakingRhythm` — 創作画像対象・ニュース除外、文学的な文体と長さの指示。
- `SQLiteThoughtRepository`の`attachGeneratedThoughtPhotos`／`fetchThoughtPhotos`／`create(photoJPEGs:)` — schema v30、最大4枚の原子的保存と旧1枚目の互換。
- `ThoughtStore.attachCloudCreativeImages`／`attachAutomaticNewsImageIfDue` — 同期後の新規創作投稿への画像追加、24時間4枚の試行予算。
- `TimelineView.swift`の`ThoughtPhotoView`／`ThoughtGalleryViewer` — 枚数別グリッドと全画面・拡大。`NewThoughtComposerView`は4枚の写真選択。
- `CloudBackend/src/domain.py`の`post_style`／`build_prompt`と`news.py`の`Page`／`article` — slot別の文体・長さ、公式画像メタデータの許可host検証。
- `ThoughtMediaTests`／`testFourImagesOpenSelectedImageFullscreenAndClose` — 複数保存・移行と4枚目の全画面表示。


## AWS画像生成・配信

- `CloudBackend/src/media.py` — 対象人物、24時間4枚予約、OpenAI画像生成、JPEG境界、S3保存/cleanup。
- `service.py`の`worker`／`app_route` — 画像付き投稿の原子的確定、認証付き画像取得・人物画像設定API。
- `infra/template.py` — media/*限定のWorker書き込み/API読み取り、Worker240秒、画像用app routes。
- `CloudPost.swift` — 任意images/imageState、連番index/SHA形式・4枚の境界。
- `ThoughtStore.downloadCloudImages` — 永続的な取得待ち、SHA検証・端末保存。AWS投稿の端末側生成を置き換える。

## AIブログ・休止

- `CloudBackend/src/blog.py` — 複数投稿から記事JSON生成・入力境界・escape済みHTML組み立て。
- `service.py` — PERSONA_REST／ARTICLES、休止判定・記事の原子的保存、GET /v1/app/articles。
- `TimelineView.swift`内`AIBlogView`／`BlogHTMLView` — 専用タブ・ページ読み込み・SHA検証済みJPEGをサムネイルと記事ヘッダーへ共用、JavaScript無効の非永続WKWebView。
- `media.py`の`prepare(article_header=True)` — 記事画像を1枚生成。通常24時間4枚枠とブログ専用日次3試行枠を分離して予約・非公開S3保存。

- `service.py`の`worker(kind=daily-blog)`／`infra/template.py`の`BlogSchedule` — 毎日9時からの生成と毎時再確認、BLOG_DAILYによる同日公開1件・最大3試行、日付での人物巡回。

フォローAPIのGateway認証ルート: `CloudBackend/infra/template.py`の`AppPersonaFollowGet`／`AppPersonaFollowPut`。Workerの非生成確認は`SYSTEM/FOLLOW_ACTIVITY`（本文・秘密値なし）。

## 管理ペルソナ設定JSON

- `CloudBackend/src/persona_backup.py` — 管理用export/preview/restore、設定検証・差分・競合防止・原子的適用。
- `CloudBackend/tests/test_persona_backup.py`、`CloudBackend/tests/test_admin_backup.cjs` — API境界、競合rollback、差分表示とJSON解析。

## 日次上限・AI入力予算（2026-11-20）

- `ThoughtCore/Thought.swift`／`ThoughtRepository.swift`／`SQLiteThoughtRepository.swift`: `publishedNewsCount`、保存transactionでの20件確認、再試行状態への件数復元。`ThoughtCoreTests/NewsPublicationLimitTests.swift`で再オープンと古い読み取り・日付・人物単位・rollbackを検証。
- `ThoughtCore/ReviewSummary.swift`: `AIRequestInputBudget`、型付きの入力超過エラー、Provider／Firebase境界。`AIAPIUsage.swift`はローカル中止を別分類で記録。
- `AiTextApp/App/OpenAIReviewSummaryClient.swift`: 直接Responses APIと画像生成の送信前検査。`TimelineView.swift`の`AIInputBudgetNotice`を投稿／返信・日次／週間の確認画面で共用。
- `CloudBackend/src/domain.py`の`encode_ai_request`と`service.py`の`request_openai`: 秘密値取得・外部通信より前に本文／指示とJSONサイズを検査。
- `ThoughtCoreTests/AIRequestInputBudgetTests.swift`／`CloudBackend/tests/test_ai_input_budget.py`: 境界・Unicode・通信前中止・原文不変をモックで検証。

## 管理Webの使用量集計

- `CloudBackend/src/usage_dashboard.py` — GET /v1/usage、JST期間の成果物集計、必要項目Query、取得上限と欠損の明示。
- `CloudBackend/tests/test_usage_dashboard.py`、`CloudBackend/tests/test_admin_usage.cjs` — JST境界・欠損・権限・ページ上限・人物絞り込み・取得失敗。

- `CloudBackend/src/token_pricing.py` — 確認日付きStandard単価、モデル完全一致、キャッシュ/長文加算、整数nanoUSDと未計算・仮定件数。`usage_dashboard.py`と管理画面の概算・モデル別計算根拠に接続。

## 資料検索状態・記憶取得・画面分割（2026-11-20）

- `ThoughtCore/ExternalBrain.swift`: `ExternalBrainRetrievalResult`／`ExternalBrainRetrievalStatus`で未準備・許可なし・該当なし・失敗・取得成功を区別。`PersonalMemory.selected/context`は共有先・承認・日時で絞ってから関連性と更新順で選択する。
- `AiTextApp/App/LocalKnowledgeLibrary.swift`: iCloud索引からの取得結果を型付き状態で返す。`TimelineView.swift`の送信前画面で理由を表示し、`ThoughtReplySourcesView`は投稿詳細の出典を背景で読む。
- `AiTextApp/App/ThoughtStore.swift`: 生成済みAI返信を背景でpublishし、`refreshAfterSavedThought`で保存後の一覧／会話／返信／タグ等を背景取得。commit後の表示失敗は保存失敗と区別。
- `AiTextApp/App/AIBlogView.swift`: AIブログ一覧・本文・ヘッダー取得、閲覧時のh2／h3目次生成・節リンク・読書用スタイルとJavaScript無効のHTML表示。既存処理をTimelineViewから分離。
- `AiTextApp/App/AIInputBudgetNotice.swift`: 送信前の文字使用量・上限・超過案内の共通部品。
- `ThoughtCoreTests/KnowledgeRetrievalStatusTests.swift`／`PersonalMemoryRetrievalTests.swift`: 検索前の条件・許可外資料除外、古い関連記憶・共有先・承認・未来時刻・原文不変を確認。

- `CloudBackend/src/media.py`の`prepare`と`service.py`の`search_specialty`／保存transaction — 画像バッチのモデル・usageと請求対象のWeb検索回数を既存保存に同梱。`token_pricing.py`は画像種別単価と検索回数料、`usage_dashboard.py`は旧画像の上限付き読込と本文/画像/検索内訳を担当。

## 月額の概算予算

- `CloudBackend/src/monthly_budget.py` — 設定GET/PUT、JST月次counter初期化、警告/停止判定、外部呼出予約と精算。
- `service.py`の`request_openai`／Worker、`media.py`の`prepare` — 共通lease下で各有料呼出直前の予算確認、未保存usageの精算、画像追加停止と生成済み本文の保持。
- `usage_dashboard.py`の`budget_seed` — budgetMeteredを除外した旧成果物の一度だけの取込。
- `CloudBackend/tests/test_monthly_budget.py`／`test_admin_budget.cjs` — 警告/上限/設定競合/不明料金/月境界/保存済み本文保持と管理画面。

## 起動時の準備境界（2026-11-20）

- `ThoughtCore/ThoughtDatabaseStartup.swift`: restore待ち確認後だけ正本Repositoryを開き、既存のmigration・health check・AIタグbackfillを適用する入口。
- `ThoughtCore/ExternalBackup.swift`: 復元途中の退避保全、marker除去による確定、失敗時の元DB／候補保持。
- `AiTextApp/App/ThoughtStore.swift`: StartupSnapshotの背景取得、共有startupTask、初期データの一括反映、ready／failed状態。
- `AiTextApp/App/AiTextApp.swift`: ready前の進捗／失敗／再試行画面と、Background App Refreshの準備待ち。
- `AiTextApp/App/ExternalBrainManager.swift`／`ExternalBackupManager.swift`: 派生キャッシュ初期化とbackup先bookmark確認の背景化。
- `ThoughtCoreTests/ThoughtDatabaseStartupTests.swift`: 起動／復元順序と、失敗時の正本・候補・退避・WAL／SHMの保全。

## Web共有投稿・AI会話

- `CloudBackend/src/workspace.py` — 追加専用投稿、commit順cursor、会話末尾条件、非同期返信のclaim、既存lease・月次予算の利用。
- `CloudBackend/admin/workspace.js` — 投稿・会話UI、同じUUIDでの再送・復旧、画面内限定の返信状態確認。
- `ThoughtCore/CloudPost.swift` の `CloudWorkspacePost` — 旧CloudPostと分離した共有投稿形式。
- `SQLiteThoughtRepository.importCloudWorkspacePost`／`cloudWorkspaceCursor` — 原子的取り込みと保存済み位置。
- `ThoughtStore.syncCloudWorkspace` — 最大1,000件の追加取得。
- `CloudBackend/tests/test_workspace.py`／`test_admin_workspace.cjs`、`ThoughtCoreTests/CloudWorkspacePostTests.swift` — API・UI・端末保存の境界。

- `CloudBackend/admin/workspace-modes.js` — 共通メニューの画面URL、History API、戻る／進む、画面・スクロール位置の復元。

## AI設定同期・画像分離

- `CloudBackend/src/persona_assets.py`: 改訂一覧、一括取得、原本検証、互換応答、段階移行。
- `CloudBackend/scripts/migrate_persona_icons.py`: 既定プレビュー、設定JSON退避後の人物単位移行。
- `ThoughtCore/SQLiteThoughtRepository.swift`: schema32、`importAIPersonas`の一括保存、同期状態・参照設定・画像保存。
- `AiTextApp/App/ThoughtStore.swift`: `syncCloudPersonas`、差分20人単位・画像10枚まで・背景処理。
- `CloudBackend/tests/test_persona_sync.py`、`test_admin_persona_icons.cjs`、`ThoughtCoreTests/CloudPersonaSyncTests.swift`: 保持・互換性・失敗・再開の検証。

- `CloudBackend/src/media.py`の`prepare`: 明示ON人物の通常画像、`SYSTEM/IMAGE_POLICY`による投稿ID固定の抽選（本番10%）。`test_image_probability.py`が境界・非消費・ブログ除外を検証。

- `CloudBackend/scripts/register_music_tv_persona.py` — 音楽番組担当の人物・人数・フォローを原子的に登録。既存人物は上書きせず、S3 JPEGを照合する。

## AWSプロフィール・@ID切替

- `CloudBackend/src/user_profiles.py`: プロフィール入力検証・一意@ID・改訂保存・S3画像・初回領域の引継ぎとWORKSPACE_*のUUID別Scope。
- `CloudBackend/src/workspace.py`: リクエストとWorkerイベントのプロフィール伝搬、投稿・会話・返信ジョブ・sequence分離。
- `CloudBackend/admin/user-profiles.js`／`workspace.js`: Webの選択・作成・保存と本人表示、リクエストとブラウザ記録の分離。
- `AiTextApp/App/CloudConnection.swift`: CloudUserProfile、UserProfileSelection、WorkspaceリクエストのUUID指定。
- `AiTextApp/App/AiTextApp.swift`／`ThoughtStore.swift`／`TimelineView.swift`: Store再作成、AWSプロフィール保存・取得、編集・@ID切替・現在ID表示。
- `ThoughtCore/UserProfileStorage.swift`／`ThoughtCoreTests/UserProfileStorageTests.swift`: UUID別の保存先と既存SQLite保持・分離検証。
- `CloudBackend/tests/test_user_profiles.py`／`test_admin_user_profiles.cjs`: API・@ID変更／再利用・本文／会話／ジョブ分離・UI失敗時入力保持の回帰。

- `CloudBackend/scripts/register_coffee_ai_personas.py` — コーヒー2人／AI情報3人の固定UUID定義と原子的追加。
- `CloudBackend/tests/test_coffee_ai_personas.py`／`test_admin_persona_genres.cjs` — 追加境界・保持・競合rollback、一覧のジャンル複合検索。

- `CloudBackend/src/weekly_news.py`／`CloudBackend/tests/test_weekly_news.py` — 公式ニュース候補・3件の日本語要約・週単位予約・既存予算内の保存。

- `CloudBackend/scripts/register_anime_vtuber_personas.py`／`CloudBackend/tests/test_anime_vtuber_personas.py` — アニメ・VTuber公式情報4担当、56→60人登録・設定・保持・競合rollback。

- `CloudBackend/admin/workspace.js`の`renderGenreDiscovery` — ホーム右側の得意ジャンルと該当AI、名前からのプロフィール導線。分類は`app.js`の`personaGenres`を共用。
- `TimelineView.swift`の`personaGenreTags`／`AIPersonaManagementView` — iPhoneの自動分類、得意ジャンルPicker・タグ・名前／ジャンル検索。


## ニュース画像のURL参照

- `CloudBackend/src/news_images.py` — 公開HTTPS画像URL検証、RSS画像抽出、許可hostの記事候補抽出、AIごとの画像選別指示・画像入力API判定、www有無のhost照合、Met公式作品APIの作品ID／公開図版照合、ニュース判定。画像自体は保存しない。
- `service.py`／`weekly_news.py`／`media.py` — `source_only`保存、代替画像生成・S3保存の禁止、ニュース担当の生成ヘッダブログ除外。
- `ThoughtCore/CloudPost.swift`の`ArticleImageURL` — URL検証・共有用画像メタ情報解析。
- `ThoughtStore.swift`の`NewsArticleImageLookup`／`Thought.swift`の`GenerateAIPost` — 端末ニュースの出典・画像URL snapshot、転送禁止の一時取得。
- `TimelineView.swift`の`ThoughtPhotoView`、`admin/workspace.js`の`media`、`admin/app.js`の`openPost` — 記事参照を優先し、失敗は本文のみ。

## 自動投稿の事前見送り

- `CloudBackend/src/generation_preflight.py`: 入力hash・有限の待機時間・変更時解除。
- `CloudBackend/src/service.py`: 通常Workerの有料検索前の判定とJOBS記録。
- `CloudBackend/tests/test_generation_preflight.py`と`test_backend.py`: 境界と外部生成の未呼出し。

- `CloudBackend/admin/app.js`の`renderPersonaCards` — プロフィール用名前・アイコン、直接フォロー、独立した設定ボタン。`filterList`で名前・ジャンル・フォロー中を複合検索。
- `workspace.js`の`createFollowButton` — 一覧とプロフィール等で既存フォローAPI・処理中状態・失敗表示を共用。

- `TimelineView.swift`の`AIPersonaManagementView` — AI一覧の名前・アイコンからの直接プロフィールNavigationLinkと常時表示の`CloudPersonaFollowButton`。折りたたみは使わない。

- `TimelineView.swift`の`AIPersonaManagementView.loadFollowStates` — 未取得フォロー状態の順次取得・350ms間隔・429再試行。`connection`の変更を監視して名前／ジャンル／フォロー中の複合検索と件数を更新。

- `CloudBackend/admin/app.js`の`readPersonaListFilters`／`restorePersonaListFilters`／`savePersonaListFilters` — AI一覧の検索語・ジャンル・フォロー中をlocalStorageへ保存／復元。
- `AIPersonaManagementView` — 同じ3条件をAppStorageへ保存し、未提供ジャンルのみ解除。Web共通ナビは`index.html`のmain先頭、`style.css`末尾の上部タブ指定で表示。

## Web UIの操作保護と資料取り込み（2026-11-22）

- `CloudBackend/admin/app.js`の`runFrom`／`run` — フォーム／関連操作グループの待機制御・二重実行防止・局所通知。
- `personaEditSnapshot`／`beginPersonaEditing`／`canLeavePersona`／`closePersona` — AI編集の未保存・保存中の終了保護。`workspace-modes.js`は画面URL変更前と履歴復元時に同じ判定を使用。
- `renderDocumentRow`／`renderDocumentFolders` — 要約・詳細とディレクトリ階層。`prepareDocumentImport`／`importPreparedDocuments` — 選択時のプレビューと確認後の保存・部分失敗再試行。
- `renderPublicFeeds` — 取得済み配信の検索・失敗／期限切れ絞り込み。`workspace.js`の投稿操作行は結果を投稿付近に表示。
- `CloudBackend/tests/test_admin_ui_safety.cjs` — 操作の非同期制御・未保存・資料取り込みのモック回帰。

- `workspace-modes.js`の`capturePosition`／`lastHome` — 履歴ごとの位置に加えて最後のホーム読書状態を保持し、上部タブでのホーム再訪へ引き継ぐ。`workspace.js.restoreAnchor`は基準投稿を表示してから位置を補正。

- `workspace-modes.js`の`tabPositions`／`retainedPanels` — ホーム・AI一覧・参照資料の最後の位置をタブ別に保持し、新規のタブ再訪履歴へ引き継ぐ。履歴エントリーごとの位置と分離する。

## WebのAIレター・AIブログ

- `CloudBackend/web-reading/reading.jsx` — 局所React画面、受信箱・記事一覧／本文、認証付き画像・SHA照合、HTMLの文章要素限定変換、ログアウト時のstate破棄。
- `CloudBackend/admin/reading.js` — 静的配布用の生成bundle。`workspace-modes.js`の`#/letters`・`#/blog`から表示。
- `CloudBackend/src/letters.py` — 端末原本の冪等な複製、20件ページ、既読の単調更新。既存serviceの所有者・scope認証を共用。
- `ThoughtStore.syncCloudLetters` — 通常クラウド同期時の送信とWeb既読の取込。関心サマリーや元投稿本文は送らない。
- `CloudBackend/tests/test_letters.py`／`CloudBackend/web-reading/reading.test.cjs` — API境界とReact表示の隔離検証。

- `CloudBackend/admin/dialog-dismiss.js` — dialogの背景クリック終了。内容から背景へのドラッグを除外し、編集画面は既存の終了保護へ委譲。
- `CloudBackend/tests/test_admin_dialog_dismiss.cjs` — 背景／内容／ドラッグと編集保護への委譲を検証。

## AIプロフィールのヘッダー画像

- `CloudBackend/admin/persona-headers.js`／`persona-headers/*.svg` — 20種類の安定ID・日本語名・パレットと同梱画像。`persona-headers-preview.html`で全種類を一覧できる。
- `CloudBackend/admin/app.js`の`renderHeaderSettings`／`updateHeaderPreview` — AI設定内の選択、プレビュー、標準背景への解除。`workspace.js`はプロフィールへ反映。
- `CloudBackend/src/persona_headers.py` — 許可IDの検証。`service.py`は保存と旧PUTでの保持、`persona_backup.py`はJSON互換を担当。
- `TimelineView.swift`の`PersonaHeaderArtwork`／`ActorProfileView.loadHeader` — iPhoneでサーバー設定を取得し、同じパレット・構図をCanvasで描画。変更はWeb管理画面から。

## Webの同梱アイコン

- `CloudBackend/assets/icons/` — Lucide／AWS公式SVGの原本、固定コミット／配布URL、ライセンス、共通アイコンCSS。
- `CloudBackend/scripts/embed_web_icons.py` — SVGを検査してHTMLのsymbolへ埋め込み、静的アイコン・動的適用JS・ライセンス表示ファイルを生成。
- `CloudBackend/admin/icons.js` — 動的な見出し・ボタンへのSVG追加、既存画像の除外、投稿の記号置換、タブ高に合わせた追従領域の余白。
- `CloudBackend/tests/test_web_icons.py`／`test_admin_icons.cjs` — 参照整合・重複なし・安全性・ライセンス・文字ラベル保持・動的適用の冪等性。
- `workspace-modes.js`の`retainedPanels` — ホーム／AI／参照資料に加え、設定・運用の各5画面の位置を保持。

- `CloudBackend/admin/workspace.js`の`retryFeedAppend` — ホーム取得失敗後、最新／追加の方式を保持して再試行。
- `CloudBackend/admin/user-profiles.js`の`loadVersion`／`hasUnsavedChanges` — 編集中の値とrevisionを遅延取得から守り、未保存・処理中のページ離脱を確認。
- `CloudBackend/admin/workspace-modes.js`の`reading`／`readingBack`と`CloudBackend/web-reading/reading.jsx` — ブログ／レター詳細URL・履歴、初回ページ外の項目探索と再試行。

## Webの共通デザインと投稿入力

- `CloudBackend/WEB_DESIGN.md` — 画面別の責務、Living Auroraの適用、読む幅・入力・モバイルの完了条件。
- `CloudBackend/admin/style.css` — Primitive／Semanticから部品・画面・responsiveまで整理した共通スタイル。
- `CloudBackend/web-reading/workspace-ui.jsx` — 既存React／esbuildで描画するQuickComposer。入力・保存はworkspace controllerへ委譲。
- `CloudBackend/admin/workspace.js`の`compose`／`resetComposer`／`syncPersonas` — ダイアログ、認証終了時の消去、初回AI情報と投稿表示の同期。

## Learnleafの学習Web

- `CloudBackend/web-learning/learning.jsx`／`admin/learning.js` — Reactの一覧・読書・記録UIと生成bundle。
- `web-learning/client.mjs`／`merge.mjs` — v2・本文hash・HTTP状態、Swift互換mergeとCAS再確認。
- `web-learning/fixture.html`／`fixture.mjs`／`integration-v1.fixture.json` — ローカル架空preview。admin配布対象外。
- `web-learning/config.py`／`config.example.json`／`README.md` — 公開接続設定・検証・配布順と未確認事項。

- `persona_headers.assign`／管理者用POST `/v1/persona-headers/assign` — 用意済み画像を未設定AIへ一度だけ割当。Webの`assign-persona-headers`操作から実行し、ヘッダーと改訂情報だけを条件付きtransactionで更新する。`scripts/assign_persona_headers.py`は既知IDでのプレビュー専用。

## YouTube新着担当（2026-11-22）

- `CloudBackend/src/youtube_discovery.py`: 設定検証、固定hostの公開RSS取得、時刻・再生数・包含／除外語の選別と原題／リンクの構築。
- `domain.py`の`source_settings`、`persona_backup.py`: 取得方式とYouTube設定の保存・旧PUTの保持・復元。
- `service.py`の`search_specialty`／Worker、`workspace.py`: 専用取得・生成しない投稿／会話・YOUTUBE_USEDによる原子的重複防止。
- `CloudBackend/scripts/register_youtube_personas.py`: アイコン／ヘッダー／取得設定付き3人の追加。画像と設定資産は`artifacts/persona-youtube-20261122/`。
- `CloudBackend/tests/test_youtube_discovery.py`／`test_admin_youtube.cjs`: 24時間境界、未確認除外、重複、旧PUT、復元、会話、フォーム保存。

- YouTube設定のiPhone表示: `AiTextApp/App/CloudConnection.swift`の`CloudYouTubeSettings`／`CloudPersona`、`CloudSettingsView.swift`の`CloudPersonaSourcesView`。取得方式・選別条件の閲覧、読み込み・失敗・再試行に対応（2026-11-22）。

- `CloudBackend/web-learning/markdown.jsx`／`article-links.mjs` — HTMLを実行しない記事表示、相対記事・節リンク解決、読書位置の計算。

## Web・iPhoneの表示と取得の共通改善

- `AppTheme.swift`の`WorkspaceSettingsLabelStyle`／`WorkspaceEmptyState`: 設定のシンボル配置と読書一覧の空状態。
- `admin/app.js`の`loadPersonaDisplay`: 統計取得とは独立した人物・画像参照情報の描画。`api`は共有取得枠とGET再試行、`drainPersonaIcons`は非表示行の除外。
- `test_admin_page_contract.cjs`／`test_admin_persona_display.cjs`: 画面枠・初期化要素の欠落と管理取得に依存しない人物表示・ログアウト境界を回帰。

学習の独立URLは`#/learn`（一覧）、`#/learn/articles/{articleId}`（本文）、`#/learn/records`（本人記録）。2026-11-22の読取専用本番配布と認証待ちは`sessions/2026-11-22-learning-web-production.md`を参照。

## 美術系3担当（2026-11-22）

- `CloudBackend/scripts/register_art_personas.py`: 東京美術館・絵画・過去の画家と展覧会の担当、公式検索先、ヘッダーの定義。
- `register_youtube_personas.py`の`main(entry_factory, icon_names, description)`: 個別アイコンのS3照合と共通の原子的な追加。従来のYouTube実行引数は保持。
- `CloudBackend/tests/test_art_personas.py`／`test_workspace.py`: 役割・検索範囲・保持・競合取り消し・美術の検索会話。素材と設定JSONは`artifacts/persona-art-20261122/`。

- `CloudBackend/admin/browser-ui.js` — 共通投稿・アカウントメニュー、画面／操作検索、通常リンクとキーボード操作。

- `CloudBackend/admin/screen-ui.js` — 設定項目への移動と、既存学習検索結果の分類／学習状況による表示補助。

## AI検索・本文生成の診断

- `CloudBackend/src/ai_generation.py` — 呼び出し別の診断保存・安全なエラー分類・token数・JSON schema・本文形式検査。`AI_DIAGNOSTICS#jobId`を既存Tableへ90日保持。
- `service.request_openai`／`_request_openai_response` — 予算精算を維持した診断経路、HTTP／通信timeout／接続／応答JSON不正の区別。
- `service.call_openai`／`search_specialty`、`blog.generate`、`weekly_news.generate/run` — 本文と検索の上限・厳格形式・検査結果の記録。
- `CloudBackend/tests/test_ai_generation.py` — 診断の非機密化・保存障害・再生成なし・実DynamoDB形式での検索／本文記録を検証。

## Web共通操作のReact移行

- `CloudBackend/web-reading/browser-ui.jsx` — 投稿入口・アカウント・操作検索のReactコンポーネント、既存nodeとrouterへのadapter、認証終了時の破棄。
- `CloudBackend/admin/browser-ui.js` — `npm run build:browser`で生成する静的配布物。直接編集しない。
- `CloudBackend/web-reading/browser-ui.test.cjs` — 下書きとnode／listener保持、キーボード、未保存確認、実routerとの履歴、終了後操作の抑止。
- `CloudBackend/web-reading/preview-browser.cjs` — 実HTML／CSSとbundleをローカルで確認する外部通信・実保存なしのfixture。
- `CloudBackend/web-reading/README.md` — Reactと既存controllerの所有境界、段階移行の順序・受入条件。

- `CloudBackend/admin/detail-ui.js` — プロフィール内投稿検索、記事目次・本文内検索、投稿詳細の操作バー。返信入力はworkspace controllerへ委譲。

## Web主要画面のReact表示層

- `CloudBackend/web-reading/views.jsx` — AI／資料／投稿・会話／発見／統計／切り替え／復元等の表示、root管理、controllerとの互換境界。
- `CloudBackend/web-reading/generate-form-contract.cjs`／`build-views.cjs` — 配布HTMLの静的画面／フォーム契約を抽出し、依存追加なしでviews.jsへビルド。--admin-dirで本番候補を指定。
- `CloudBackend/admin/views.js` — 生成配布物。HTMLからapp.jsより前にdeferで読み込む。
- `CloudBackend/web-reading/views.test.cjs` — 実HTML／controller／bundleの統合テスト。SECONDBRAIN_ADMIN_DIRで候補を検証。
- `CloudBackend/web-reading/preview-migration.cjs` — 実controllerと架空データのGET専用ローカル確認画面。

## 静的画像の自動バージョン付き配布

- `CloudBackend/scripts/static_assets.py`: 同梱画像の内容SHA付き複製・URL対応表・HTML／CSS／JS参照の生成。`deploy.py`から通常配布時に自動実行。
- `CloudBackend/admin/static-assets.js`: ローカル用の等価URL resolver。配布時は生成済み対応表へ置換し、persona-headers.js／user-profiles.jsから参照する。
- `CloudBackend/tests/test_static_assets.py`: 画像変更とURLの対応、旧画像保持、静的／動的参照とcache policyの検証。

## AI整理・ミオ管理補助（2026-11-23）

- `CloudBackend/src/mio_agent.py`: ミオ専用の読取ツール、上限付き会話、優先巡回。
- `CloudBackend/scripts/reorganize_personas.py`／`persona_consolidation_plan.py`: 設定退避に基づく改訂番号付き削除・統合。
- `CloudBackend/src/youtube_hololive_channels.json`: 公式プロフィールから確認した70人のチャンネル名簿。
- `youtube_discovery.refresh_hololive`／`cover_channels`: 共有巡回と新着カバーの公開検索・実RSS照合。
- `CloudBackend/tests/test_mio_agent.py`／`test_persona_reorganization.py`: 読取許可・ループ上限・選出と整理計画の境界。

## 削除済みAIの投稿抹消

- `CloudBackend/scripts/purge_persona_content.py`: 本文を退避せず、削除済みAIの投稿・複製・履歴・対象S3画像versionを限定削除するプレビュー／apply。
- `CloudBackend/src/letters.py`: ERASED_PERSONASによる再送拒否と保存transactionの競合防止。
- `CloudBackend/tests/test_persona_content_erasure.py`／`test_letters.py`: 保持対象の保護、画像境界、レター復活防止。

## iPhone・SQLiteバックアップの指定AI投稿消去

- `CloudBackend/scripts/sanitize_persona_sqlite.py`: 投稿者UUIDで限定したSQLite物理消去、保持データ照合、secure_delete／VACUUM、外部manifest更新。
- `AiTextApp/App/ExternalBackupManager.swift`の`SelectedBackupErasureTransfer`: DEBUG保守用の元SHA・WAL照合付き反映と、選択済み外部backupの転送。
- `CloudBackend/tests/test_sqlite_persona_erasure.py`: 他の投稿・写真・返信・レター保持と本人拒否。

- `CloudBackend/src/persona_monitoring.py`: 指定8人の通常日次枠、ミオの10分監視、公式重大情報の候補・優先選出・重複防止、共通状態API。`service.py`のWorker／admin route、`mio_agent.py`の限定ツールから共用する。

- `CloudBackend/src/official_watch.py`: 美術館・リコールの公式HTML告知解析、日付精度、初回基準と新規／更新観測。`public_feed_sources.json`の監視専用4配信と連携。
- `ThoughtCore/MioManagement.swift`: iPhoneのミオ専用管理情報、再確認依頼の判定とprompt指示。`ThoughtStore.mioManagementContext`が所有者app APIから取得して返信／生成promptへ接続する。

### 毎時の天気bot

- `CloudBackend/src/weather_bot.py`: 気象庁JSONの読取・品質と鮮度・東京地方の対象時間帯・体感温度の参考推定、OpenAIの服装案内、毎時の排他と投稿。
- `CloudBackend/scripts/register_weather_persona.py`: bot役割・固定UUID・専用アイコン・フォローの初回登録。
- `CloudBackend/tests/test_weather_bot.py`: 気象データ境界と毎時WorkerのMoto回帰。
- `artifacts/persona-weather-20261123/`: アイコン原本・配布JPEGと生成プロンプト。

## 本とNASAの公開API（2026-11-23）

- `CloudBackend/src/knowledge_apis.py`: Open Libraryの動的年範囲、書誌選別、NASA APOD Basic JSONの正規化。`public_feeds.py`から共有取得・参照へ接続。
- `CloudBackend/scripts/register_books_cosmos_personas.py`: 本・宇宙の2人の安定UUID・指示・API担当・抽象アイコン登録。並行作業の`register_knowledge_personas.py`とは別。
- `CloudBackend/tests/test_knowledge_apis.py`: 年範囲・不正候補・日時・host・キャッシュ失敗・生成／保存経路の境界。
- `artifacts/persona-knowledge-20261123/`: 抽象アイコンの原本・512px JPEG・生成プロンプト。

- `CloudBackend/src/persona_roles.json` / `persona_roles.py`: 分野と主役・担当境界、承認済み26人、共有出典の公開記録・重複回避。
- `CloudBackend/src/domain_workflow.py`: 分野別指示API、状態・改訂・判断結果、担当処理、ミオの毎時／変更時分析報告。
- `CloudBackend/scripts/apply_persona_role_plan.py`: 26人の役割と常設指示の原子的反映。並行追加の人物を保持する。
- `AiTextApp/App/MioDirectManagementClient.swift`: iPhoneのミオ会話に限定した管理ツール、所有者app認証とプロフィール境界、最大3応答・4ツール・2書込。

- `CloudBackend/src/worker_observability.py`: 自動投稿Workerの開始／完了・早期終了・失敗段階とtransaction操作のCloudWatch診断。入力・本文・例外messageを出力しない。
- `CloudBackend/tests/test_worker_observability.py`: 診断での秘密値非出力、例外と結果の保持、ログ障害時の継続を検証。
- `CloudBackend/src/source_exploration.py`: NDL／Crossref／Wikipediaの公開テーマ検索、共有cache・同時取得抑制、書誌と新着の区別。`mio_agent.py`の`explore_public_sources`と`domain_workflow.py`の`POST /v1/domains/{domain}/explore`で共用する。

## 公開API担当への専属解説返信

- `CloudBackend/src/knowledge_commentary.py`：固定4ペア、遅延候補、追加調査と生成、親子／予算／排他／重複防止。
- `CloudBackend/scripts/register_knowledge_commentators.py`／`configure_knowledge_commentary.py`：4人とアイコンの登録、配布後の有効化・直近各1件の初回候補。
- `CloudBackend/tests/test_knowledge_commentary.py`：遅延・単独巡回の除外・成功保存・親消失／編集・停止・上限・再試行・中断の境界。
- `ThoughtCore/CloudPost.swift`／`SQLiteThoughtRepository.importCloudPost`：任意parentIdをrepliesToと返信来歴へ原子的取込。
- `CloudBackend/web-reading/views.jsx`／`admin/workspace.js`：既存一覧の返信元抜粋。

- `CloudBackend/src/operational_logs.py`: 所有者Web向けの最大500件の失敗履歴取得と、非公開S3への明示的JSON保存。
- `CloudBackend/web-reading/operational-logs.jsx`: 稼働状況のログ欄・JSONダウンロード・前日UTCのAWSサービス別日額1/3 USD警告。既存views bundleへ統合。

## AIペルソナの引用投稿（2026-11-24）

- `CloudBackend/src/knowledge_commentary.py`：専属解説4ペアの新規生成をquotedPostId／quotedPost付き独立投稿へ保存。旧KNOWLEDGE_REPLY重複防止・日次枠は継続。
- `CloudBackend/web-reading/views.jsx`と`admin/workspace.js`：本文の下の引用元カードと全文・出典表示への委譲。`admin/app.js`の`openPost`は詳細内の引用元にも対応。
- `decisions/0037-persona-quote-posts.md`：snapshotと既存返信保持・iPhone境界。

- `CloudBackend/src/normal_rotation.py`: 通常担当の永続カーソル選択、予約transaction用CAS操作、日次上限・休止時の非生成advance。優先処理から分離する（Decision 0038）。

- `CloudBackend/src/source_evidence.py`: 見出しだけの通常共有資料への許可済みWeb補足、公開テーマ・ドメイン制限、6時間の共有cache・usageの非二重計上。Decision 0039を参照。

### 日次ペルソナ集計（ISS-022・未配布）

`CloudBackend/src/daily_persona_digest.py` は純粋集計/表示、`persona_digest_adapter.py` は所有者管理GETの本文なし投影、`digest_reservation.py` は隔離SQLite上の原子的予約。実配信・定期実行は未接続。
