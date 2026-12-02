## 公開テーマによる資料探索（2026-11-23）

`source_exploration.py`はニュース配信とは独立してNDL SRU／Crossref／日本語Wikipediaを検索する。固定endpoint・転送禁止・6秒timeout・応答1MB・各5候補。検索語は公開テーマ100文字以内だけを送信し、人物設定・会話・内部資料を外部へ送らない。`SOURCE_EXPLORATION`に検索先＋検索語hashで6時間共有cache、失敗15分、同時取得lease120秒、TTL7日。外部LLMと記事本文取得は行わない。書誌の出版表記と取得日時を分け、論文結果・査読・撤回状態や書籍本文を推測しない。Wikipediaは二次資料の背景探索と明示する。

所有者adminの`POST /v1/domains/{domain}/explore`と、ミオ専用`explore_public_sources`から共用する。iPhoneの既存ツール一覧取得でも公開される。毎時分析へ資料不足時の探索と担当依頼を案内し、担当指示の`publicQuery`がある場合は共有フィードがあっても公開検索を実施する。科学技術ではCrossref、他分野ではNDLも併用し、既存Web検索の有効設定・許可domain・予算・usage経路を保持する。検索候補は既紹介判定を通し、最大2参照を担当判断へ渡す。通常巡回は従来の共有cache優先を維持する。

## AIごとの記事画像選別（2026-11-23・本番反映済み）

取得hostは設定domainとwww有無だけを同一視し、任意subdomainへの拡張はしない。Metの個別作品ページは公式Collection APIへID照合し、public domainの作品図版と作者・作品名を候補へ渡す。HTMLの取得制限がある場合も、作品と無関係な画像で代用しない。実確認と制約は`sessions/2026-11-23-news-art-image-quality.md`。

`source_settings`は`imageSelectionPolicy`（charts／artwork／none）と`imageSelectionInstructions`（最大2,000文字、省略保持・空文字解除）を検証する。`news_images.enrich`は許可hostの記事から全体最大6候補を収集し、投稿本文・専用指示・候補画像をResponses APIへ一度だけ送る。広告領域・小画像・ロゴ等を事前除外し、採用は候補番号に限定。原則0〜1枚、2枚目には別の重要情報と必要性の説明を要求する。出典ごとに最大1画像、投稿全体最大2画像。API失敗・画像取得不可・予算不足は画像なしで本文保存を続ける。月次予算・usage精算は既存request経路、診断は`image_selection`段階として記録する。画像自体の生成・S3保存は行わない。既存保存済み投稿は書き換えない。端末独自生成の旧画像取得経路は今回変更していない。

## snapshot・外部backup・資料／Web操作の保全（2026-11-22・未検証）

公開snapshotは同じdirectoryの一時ファイルを完成後にrenameし、正本・WAL・SHMへの出力を拒否する。外部backup作成はprocess内で直列化し、世代切替の巻戻し失敗や退避残留では新旧snapshotを保持して停止する。復元markerを伴わないpendingも無視しない。iCloud検索・原文取得はrefresh世代、Web投稿・フォロー・一覧・controlsはsession世代で旧結果を破棄する。詳細は`sessions/2026-11-22-backlog-batch-hardening.md`。未検証・未配布。

## iPhoneの同期ページと認証世代（2026-11-22・未検証）

Web投稿の同期は`CloudWorkspacePostPage.validate(after:)`で全行とcursorを検査後、既存の原文単位transactionへ渡す。ページ全体の保存transactionではない。`CloudConnection`はOAuth callback・token更新・API通信をsession世代、Web投稿／会話を選択プロフィールへ限定する。人物別のフォロー要求世代と書込状態で一覧・プロフィールの旧GET反映を防ぐ。詳細は`sessions/2026-11-22-backlog-priority-fixes-fourth.md`。未検証・未配布。

## バックアップ背景処理と認証終了の境界（2026-11-22・未検証）

外部backup／復元のファイル処理は`ExternalBackupManager`から背景へ委譲し、進捗・状態反映と再入拒否はMainActorで管理する。復元準備は確認時manifestと再検証・copy後の一致を条件にする。Webのプロフィールと共通APIは認証終了でsession世代を進め、旧応答と待機／再試行を次sessionへ持ち越さない。送信済みサーバー書込の取消を保証する仕組みではない。詳細は`sessions/2026-11-22-backlog-priority-fixes-followup.md`。

## 復元準備の候補保全（2026-11-22・ローカル実装／未検証）

`RestoreCoordinator.stageRestore`は検証済み候補とmarkerを一時フォルダ内でそろえてから`RestorePending`へ移す。既存pendingは上書き・削除を拒否して保全する。起動時の適用・rollbackは従来の境界を維持する。今回テスト・配布は未実施。詳細は`sessions/2026-11-22-backlog-priority-fixes.md`。

# Architecture

用語・旧名と内部名称の対応は[`TERMINOLOGY.md`](TERMINOLOGY.md)を参照。型名・パス・保存形式は既存の名前を維持する。

## Webの段階的React移行（2026-11-22）

共通ヘッダーの投稿入口・アカウントメニュー・操作検索を`web-reading/browser-ui.jsx`から静的bundleへビルドする。既存CSS・DOM ID・HTMLのscript順を維持する。React rootは共通操作のコンテナに限定し、検索dialogはbodyへのportal、プロフィール・ログアウト等の既存nodeは専用の空コンテナへ移して元のイベントを保持する。投稿フォーム・本人プロフィール編集・API・認証は既存controllerが所有する。共通ナビリンクは既存routerへのadapterとし、通常操作だけを委譲し修飾キー操作や処理済みクリックを再実行しない。

AIブログ／AIレター・投稿入口・学習も既存React実装。後続で一覧・資料・統計等はviews.jsxへ移し、主要画面／非制御フォームは静的HTML契約からReact初期描画する構成になった。保存・認証・再送等のcontrollerと互換fallbackは保持する。S3＋CloudFrontとCognito／API Gateway／Lambda等の役割は変更しない。方針はDecision0030、移行計画と所有境界は`CloudBackend/web-reading/README.md`を参照。

## 公開情報の共有キャッシュ（2026-11-20）

`public_feed_sources.json`の固定24配信先をLambda配布物に登録し、`public_feeds.py`がRSS2/RDF/Atomとポケモン・ピジョン公式の公開JSON一覧を解析する。任意URL登録・記事本文の追加取得・転送先自動追跡はしない。メーカーの公式発表とTeslaの第三者専門報道を区別する。記事リンクはHTTPSかつ配信先別host許可リスト内に限定する。

既存Workerの`kind=public-feeds`を15分Schedulerから呼び、人物・生成の有効状態とは独立して共有取得する。`PUBLIC_FEEDS/{sourceId}`の条件付きnextAttempt予約で手動操作・重複実行・全人物間のHTTP取得を共有し、失敗時も通常間隔まで再試行しない。4並列、1応答5MBまで。ETag/Last-Modifiedの条件付き取得、304時のsnapshot保持、失敗時の過去情報保持に対応。取得にLLMは使わない。キャッシュは各8件・見出し160文字・本文抜粋320文字まで上書き。公開日時のない情報・未来・媒体別の対象期間外を除外する。

`SYSTEM/PUBLIC_FEED_SETTINGS`のenabledとrevisionが全体設定。初期有効。管理scope・所有者認証後の`/v1/public-feeds`（GET）、`/settings`（PUT）、`/refresh`（PUT）だけで操作し、GETでは外部HTTP/生成を行わない。取得時刻が古い情報・直近取得失敗の情報はAIへ渡さない。管理画面では保持情報と失敗・期限切れを区別する。

AWS通常投稿は公開テーマと見出し・抜粋・カテゴリの文字一致で関連情報を最大2件選び、各抜粋500文字以内にする。`publicFeedSourceIds`がある人物はその担当配信先だけを使い、通常人物編集でも保持する。一致時は有料専門検索を追加せず、従来の内部資料・公式ニュース・Web参照合計3件の枠を維持する。原URL・公開日時・確認日時・hashを投稿のsourcesへ保存。資料の指示を実行しない、即時性や販売状況を断定しないことを生成指示に含める。取得範囲拡大による全体の日次生成枠の追加はない。ブログ・端末会話の生成経路は今回変更しない。


## AI設定と利用者操作の境界（2026-11-20）

AIの人物像・生成設定はAWS／管理コンソールが正本。iPhoneの同期は設定を取得し、端末からAWSへの設定書き戻しを行わない。管理画面で更新したname／instructions／topicsは古いarchiveより優先する。端末だけの既存人物・投稿は削除しない。

利用者のフォローは`PERSONA_FOLLOWS`の人物UUIDキーに保持し、管理設定revisionと分離する。現行の認証は単一所有者だけを許すため、人数は0／1人。未登録は0人。Workerは有効な担当者かつフォロー中の人物だけを選び、投稿・記事の保存transactionにもフォロー条件を含める。解除前に開始済みのAPI料金は取り消せない。複数利用者化時は利用者別の関係と人数集計へ変更する必要がある。

会話・振り返りは既存の端末API接続を維持。新iPhoneクライアントの通信境界では人物設定の非GET操作を拒否し、`/follow`だけを許可する。旧クライアント互換のサーバーPUTルートは存続する。


## 会話品質パイロット（2026-11-19）

ナビィ・ミオ・ナギは既存UUIDで限定し、設定を上書きせず生成時に人物の視点を補足する。端末の返信では本人と当該人物の過去会話を最新120組まで一括取得し、本人の現在の発言との3文字単位の一致で最大3組を選ぶ。別人物・AI同士・削除済み・現在の会話・未来の返信は除外する。日時・話者・投稿IDをpromptへ含め、生成時の抜粋をsourcesに保存する。意味検索ではなく、確認済み記憶の取得方式は従来のまま。本人の会話をAWSへ新たに同期しない。

AWSは全体直近10件に加え、PERSONA_HISTORY／人物UUIDに保持する直近12件を参照する。履歴と投稿は同じtransactionで保存し、初回のみPOSTSを最大500件までQueryして補う。言い換えだけの同じ主張は生成時に見送るよう指示し、正規化一致・高い文字列類似度を保存前にも検出してrepeatedとする。数字の変更や取得済みニュース／Web根拠の更新は類似度だけで止めない。意味的重複の完全な検出は保証しない。日次試行上限と排他は維持する。

SecondBrainの現行iOS実装では、HumanとAIペルソナを`Persona`（公開上は`Actor` alias）という単一モデルで扱います。不変UUIDを参照キー、変更可能な一意`handle`を表示用IDとし、Mentionは本文とは別にActor ID、投稿時handle snapshot、UTF-16範囲を保存します。Replyは`thought_relations.repliesTo`、Continuationは`thought_relations.continues`で独立して表現します。

この文書は将来構想ではなく、2026-09-30にコードと照合した実装済み構成を記録します。Apps / Tools HubはDomain／Persistence／Default Catalog／3列タイルUI／起動処理までを現在構成として扱い、未実装の編集UIは`NEXT_FEATURES.md`へ分離します。

## System Overview

```text
SwiftUI App -> MainTabView -> ホーム / AI機能 / AIレター / AIブログ / プロフィール
  Home (TimelineView) -> ThoughtDetailView / Continuation Composer
  プロフィール -> MentionsView -> メンション・返信履歴 -> ThoughtDetailView
  AI機能 -> Persona / Provider / Usage / External Brain / Knowledge
  振り返り -> Daily Summary / Weekly Review / Journal / Thought Analytics
  Home -> 振り返り
  ProfileTabView -> ActorProfileView -> SettingsView
  SettingsView -> AIAPIUsageAnalyticsView -> LoadAIAPIUsageAnalytics
  -> ThoughtStore (presentation state)
    -> ThoughtTimeline (validation/order/delete use cases)
      -> ThoughtRepository / ThoughtTagRepository / PersonaRepository protocols
        -> SQLiteThoughtRepository (Application Support SQLite)
      -> ThoughtContinuationRepository (Thought + Relation transaction)
    -> ThoughtRelationRepository (History relation queries)
    -> LoadThoughtAnalytics -> ThoughtAnalyticsRepository (read-only SQLite aggregates)
    -> PrepareDailySummary / GenerateDailySummary -> ReviewSummaryClient / DailySummaryRepository
    -> AIAPIUsageRecorder -> AIAPIUsageRepository（best-effort metadata）
    -> ExternalBrainManager -> GitHub read-only API -> Local Markdown Cache -> SQLite FTS5 -> AI Reply Preview
    -> GenerateKnowledgeDraft -> editable Preview -> ExternalBrainDraftWriter -> GitHub drafts/ new-file-only
    -> ThoughtExporter -> ThoughtRepository
    -> ShareSheet (UIActivityViewController)
    -> ExternalBackupManager -> ExternalBackupService / RestoreCoordinator
```

## Technology Stack

- Swift 5 language mode、SwiftUI、Combine、Foundation。
- iPhone / iOS 16.0以降。Firebase Apple SDK（FirebaseCore／FirebaseAILogic／FirebaseAppCheck）はGemini用としてapp targetだけが依存し、ThoughtCoreはSDK非依存。
- Xcode projectと、CoreのLinuxテストにも使うSwift Package。

## Main Components

- `AppTheme` / `ThemeController` / `ThemeHost`: raw color・radius・durationのPrimitive、用途別Semantic、4種のTheme preset、画面強度とReduce Motionを解決するEffect境界を分離する。選択はUserDefaultsへ保存し、各タブは同じView構造のままEnvironmentのresolved tokenを消費する。常駐Effectは少数のSwiftUI Shape、静的な決定論的star、transform／opacity中心の長周期animationに限定する。

- `MainTabView`: 標準`TabView`でホーム／AI機能／AIレター／AIブログ／プロフィールの5つの主要導線を構成し、タブごとの`NavigationStack`とHomeのTimeline状態を保持する。振り返りはHome右上のNavigationLinkから開く。
- 投稿成功時は`ThoughtStore.PostNavigationRequest`を発行する。`MainTabView`がホームを選択し、`TimelineView`が投稿位置へスクロールして短時間ハイライトする。ホームではイベントに応じてNavigationPathを戻す。別タブのNavigationStackは維持し、AI投稿画面は成功後に自身の入力とプレビューを閉じる。
- `TimelineView`: Home専用。右上の鉛筆から開く投稿Composer、投稿者フィルター、Lazy Timeline、Detail、相対日時、操作メニュー、削除確認、Empty State、エラー表示。検索・振り返り・設定の重複Toolbar導線は持たない。
- `MentionsView`: 保存済みMention relationと`repliesTo` relationから、Human／AIペルソナ宛てのメンションと投稿への返信を新しい順で表示する。
- `SearchTabView`: 現在は投稿本文検索を提供し、将来Persona／Tag／ナレッジ検索を追加できる独立タブ境界。
- `InsightsContentView`: ホーム右上から開く。前日・直近の完了週の未作成の振り返り、サマリー、日記、週間振り返り、投稿の分析をまとめる。未作成期間は画面を開いたときに取得する。
- `ToolsView`: `SecondBrainAppRepository`から読み込んだcatalogを3列の正方形タイルで表示する。Nativeは閉じたfeature route、Web／Local Web／ExternalはSwiftUI `openURL`へ渡し、OSが受理しない場合は画面内Alertを表示する。
- `WeeklyReviewListView`／`WeeklyReviewDetailView`: 完了した暦週（月曜〜日曜）を選び、本人の投稿限定の週間サマリーを送信前確認後に生成する。次週プランは保存済みSummaryを入力に別AI callで候補生成し、編集・明示確定まで永続化しない。
- `ActorProfileView`: Human／AI共通のプロフィール表示。自分のProfileタブでは編集とSettingsへのToolbar導線を追加する。AIではPersona別参照資料設定、Repository、Keychain token、同期済みAGENT cacheをローカル評価し、明示GET確認が成功した場合だけ接続済みの緑ライトを表示する。
- `ThoughtAnalyticsView`: 直近30日の基本サマリー、日別／曜日別／時間帯別分布、上位タグ、Continuation件数を標準SwiftUIの縦Sectionと簡易バーで表示する完全ローカル画面。
- `AIAPIUsageAnalyticsView`: 今日／7日／30日／全期間のAI Call、成功率、文字数または完全な実測token、Feature／Persona／Provider・Model／Error、Latency、参照資料、日別推移をSQLiteだけで表示する。
- `AIProviderSettingsView`: Gemini／OpenAI／Claudeの設定入口。GeminiはFirebase構成の有無、OpenAIはKeychainへの保存と明示操作によるAPI確認結果を表示する。確認は固定文だけを生成経路へ送り、結果はメモリに置く。キーの更新・削除で結果を破棄する。Claudeは未対応。
- `DailySummaryCalendarView`: 月単位で要約済み／投稿あり未要約／投稿なしを表示し、日別詳細と明示生成の送信前プレビューへ遷移する。
- `DailySummaryContent` / `PrepareDailySummary`: `fetchHumanThoughts(from:to:)`から期間内・未削除の本人の投稿だけを取得し、Humanタグ、共通時間帯、Human同士の日内Relationをtyped previewへ固定する。AI本文は取得・prompt化せず、新規v3応答の`aiInteractions`も保存前に空へ矯正する。v1／v2保存JSONは後方互換decodeし、将来のAI Summaryは別model／画面の責務とする。
- `DailySummaryThoughtTagSuggestion`: AI応答のprompt連番をPreview内の本人の投稿 IDへ検証付きで解決する提案モデル。生成時はTagを変更せず、Detailの明示的な追加操作だけが既存Tag repositoryを呼ぶ。
- `ReviewSummaryClient`: 通常起動はOpenAI Responses APIへ直接接続し、UIテスト／CoreテストはMockを使用する。`AIGenerationProfile`が用途別の思考量と最大出力を管理する。旧ペルソナの生成元はアプリの読み込み時にOpenAIに切り替え、JSONの取り込み・書き出しにも反映する。
- `ReviewSummaryGeneratingTransport`: Firebase SDK importをapp layerへ閉じ込め、request変換、応答変換、空応答、typed errorを外部通信なしでテストする境界。
- `ThoughtDetailView`は選択した投稿を中心に表示する。`ConversationThread.currentPath`の祖先は既定で展開し（手動で折りたたみ可能）、選択した投稿を返信先または続きの元とする子投稿は同じ階層に並べる。「返信を書く」は選択した投稿へ接続する。自動返信の保存後は、現在選択中の投稿を起点に会話を再取得する。
- `ThoughtStore`: Timeline／本文検索／タグ／Continuation draftとHistory画面状態を各use caseへ接続。
- `ThoughtTimeline`: 投稿validation、日時降順sort、50件単位のTimelineページ状態、soft delete、保存の調停。
- `Thought` / `ThoughtDraft`: 原文モデルと本文の上限。人間は140文字、AIペルソナは4,000文字。
- `Persona` / `PersonaRepository` / `AuthoredThoughtRepository`: 人間／AIに共通する投稿者モデル、複数Personaの管理、任意Persona IDと投稿を同一transactionで保存する境界。固定IDの人間Personaは無効化できない。
- `AIPersonaConfiguration` / `GenerateAIPost`: Personaごとの役割・指示、ユーザー依頼からimmutableな送信前previewを作り、明示確定後の応答だけをAI名義で投稿する。4,000文字を超える応答や空応答は保存しない。
- `AIThoughtReplyPrompt` / `GenerateAIThoughtReply`: Reply先から解決したAI、対象投稿、直近Reply chain、Persona設定、同Personaの直近発言、任意の参照資料からimmutable requestを作る。モデル応答はまず未保存`AIThoughtReplyDraft`として返し、手動AI返信では「AI返信の確認クッション」がONならHumanの「投稿する」後、OFFなら生成直後にAI名義投稿、`repliesTo` Relation、reply生成来歴を同一transactionで保存する。設定はUserDefaultsへ保存し、既定はOFF。Humanの@メンションで起動するPersona AI自動返信は確認を挟まず生成・投稿する。
- `ExternalBrainCache` / `ExternalBrainIndex` / `ExternalBrainRetriever`: 単一GitHub RepositoryのMarkdownをSHA差分同期し、front matterを解析してheading単位に分割した派生cacheをSQLite FTS5で検索する。PersonaのAGENT.mdからrouteとrulesを解決し、最大5件をAI Replyまたは独立Persona Postの参考資料としてimmutable previewへ固定する。Personaを持たない日次サマリーにはrouteしない。
- `ExternalBrainManager` / `GitHubExternalBrainRemote`: Repository設定とPersona別設定、同期状態を管理するapp層。GitHub tokenはKeychainへ保存し、GitHub APIはtree／contentsのGETだけを使う。
- `KnowledgeDraft` / `GenerateKnowledgeDraft`: AI Reply、Persona Post、日次サマリーを明示操作後に再利用可能なMarkdown候補へ変換する。ローカルFTSの関連候補は最大3件で追加AI Callを使わず、生成Usageだけを`Knowledge Draft`として記録する。
- `KnowledgeDraftRepository` / `KnowledgeDocument`: Draftと正式ナレッジを分離し、Review状態、provenance、GitHub metadataをschema v12へ保存する。Draft専用FTSはtitle／body／tags／sourceを検索し、正式ナレッジはPromote後のread-only snapshotとして保持する。
- `KnowledgeQualityAnalyzer` / `KnowledgeQualityCandidate`: active ナレッジをローカル比較し、duplicate／similar／stale候補だけを生成する。candidateのopen／resolved／dismissedはナレッジ本文・状態と独立し、解析はAI APIを使わない。
- ナレッジ usage policy: AI Reply／Persona Post retrievalで取得された正式pathをSQLiteへbest-effort記録する。activeだけを集計し、Archive／Supersedeの明示操作時はローカル参照資料 indexから除外する。
- `ExternalBrainDraftWriter` / `GitHubExternalBrainDraftWriter`: read境界から分離したwrite専用境界。アプリ側で`drafts/YYYY-MM-DD-safe-slug.md`を生成し、GitHub Contents APIでshaなしの新規作成だけを許可する。同名、権限、network失敗時はPreviewのDraftを保持する。
- `AIReplyContextRepository`: 対象から`repliesTo`だけを逆向きに辿り、削除済み本文を除いた直近最大5件を投稿者付き・古い順で返す。Previewは投稿・Relation・Personaを固定し、生成直前の再取得結果と異なる場合は通信前に中止する。
- `ThoughtMention` / `ThoughtMentionRepository`: 投稿本文の文字列解析ではなく、投稿とAIペルソナ IDの単一メンション関連をatomic保存・一括取得する。メンション作成自体はAI clientを呼ばない。
- `ThoughtRepository`: create、全Timeline query、作成日時・UUIDをcursorにするTimeline page query、literal部分一致検索、日付範囲query、ID取得、全件取得、soft deleteの保存境界。
- `ThoughtTag` / `ThoughtTagRepository`: 投稿原文から独立したタグ、正規化、付与・解除transaction、投稿別／全タグ／タグ別投稿 queryの境界。
- `ThoughtAnalytics` / `ThoughtAnalyticsRepository`: typed集計結果、Calendar由来の日／時間帯境界、SQLite集計専用read境界。CRUD RepositoryやAI通信から分離する。
- `SecondBrainApp` / `SecondBrainAppRepository`: Apps / Tools catalogの独立DomainとCRUD境界。不変UUID、表示情報、`SecondBrainAppKind`、分離した`SecondBrainAppLaunchTarget`、お気に入り、表示順を持つ。投稿はApp項目に含めずCoreとして維持する。生成時にHTTPS、Local Webのlocal host、危険scheme、kind／target整合性を検証する。
- `ThoughtRelation`: 投稿本文から独立した文脈モデル。sourceは新しい投稿、targetは元の投稿で、`continues`と`repliesTo`を区別する。
- `ThoughtRelationRepository`: Relation作成、source／target方向の1ステップ取得境界。
- `ThoughtContinuationRepository`: 新規投稿と`continues` Relationを同一transactionで作成する境界。
- `LoadConversationThread`: 現在投稿から両Relationを遡ってrootを求め、全node／edge、選択地点までのcurrent path、leaf、最新leafを再構築する。`ThoughtHistory`は旧Continuation表示との互換用に保持する。
- 投稿添付写真は、写真ライブラリから選んだ画像を長辺最大1,600 px・2 MiB以内のJPEGに変換し、schema v25の `thought_photos` に保存する。投稿・投稿者・メンションと同じトランザクションで書き込み、本文検索や一覧のデータ取得とは別に表示時だけ読み込む。論理削除した投稿の写真は表示しない。写真はSQLite完全バックアップの対象。外部AIリクエストとMarkdown／JSON共有は添付画像を含まない。オプションのニュース画像生成では、保存済みのニュース本文をOpenAI Images APIへ送り、生成JPEGを同じ添付テーブルへ追加する。本文の保存とは分離し、画像AIの失敗で投稿を取り消さない。
- 本文検索は250ミリ秒の入力待ちの後、SQLiteの読み取りをメインアクター外で行う。作成日時・IDのカーソルで50件ずつ取得し、取り消した処理の結果は表示に反映しない。
- v26ではニュースの出典をペルソナと正規化URLで一意にし、投稿と同じトランザクションで記録する。既存のニュース本文から読み取れる出典を移行し、旧設定の出典履歴も既出判定に参照する。
- iCloud用索引は、資料の抜粋と更新日時・サイズを同じトランザクションで更新する。従来のキャッシュは新しい索引へ再構築する。
- `SQLiteThoughtRepository`: schema v28、投稿／Persona／Mention／Tag／Relation／AI生成情報／Persona別Provider・旧自動返信フラグ／日次サマリー／Weekly Summary／Weekly Plan／Apps catalog／AI Usage metadata、ナレッジ Review／Quality／usage metadataとDraft FTS query、旧JSON importと2世代backupを所有する正本実装。`secondbrain_apps`は既存domain tableへの外部キーを持たず、v20→v21で空tableとして追加する。v21→v22ではDefault Catalogの適用済みApp IDとcatalog versionを保持する`secondbrain_default_app_seed_history`を追加する。履歴にはApp tableへの外部キーを付けず、ユーザーがDefault Appを削除しても再生成しない。version値だけでなく実table／column／Relation制約を照合し、安全に補修可能な不足列、旧Relation制約、旧`account_id`単独UNIQUE制約は非破壊で補修する。旧PersonaはGeminiへ移行する。旧期間要約tableは既存データ互換のため維持する。
- `ThoughtExporter`: Repositoryから未削除投稿を取得し、Markdown／JSONを生成。
- `ShareSheet`: ExportファイルをiOS標準共有UIへ渡すUIKit bridge。
- `ExternalBackupManager`: Filesフォルダpicker、security-scoped bookmark、バックアップ状態と確認UIのpresentation境界。
- `ExternalBackupService`: RepositoryのOnline Backup snapshotを外部フォルダへmanifest付きで作成・検証し、`latest`／`previous`をtransaction的に回転。
- `RestoreCoordinator`: 選択世代をApplication Supportへstageしてpending化し、次回起動のRepository生成前に検証・置換・rollbackする境界。

## Data Flow

Timeline入力はBindingで140 Character以内に制限し、投稿時に前後空白を除去します。投稿とMention relationを先にatomic保存してTimelineへ即時反映し、メンションされた有効なAIペルソナごとに返信を非同期生成します。旧設定の自動返信フラグはSQLiteとペルソナJSONの互換性のために保持します。Human mentionは生成しません。生成中／失敗は元投稿配下の一時UI stateとして表示し、成功時は通常投稿、author、`repliesTo`、生成metadataを既存transactionで保存します。同じ対象にはPersona単位で一度だけ返信でき、複数AIの各1返信を許可します。

AI同士の会話は、新規のAI単独投稿（依頼投稿・ニュース投稿）の保存後に10%で開始します。投稿者と選出した相手の2人に固定し、直前の投稿へ交互に `repliesTo` を保存します。返信ごとに30%の確率で終了し、10往復で強制終了します。生成前に試行日時をUserDefaultsへ保存し、保存に成功した場合はその時刻に更新します。端末全体で直近24時間に最大5件の試行を許可し、同時に実行できる会話は1つです。設定をオフにした場合、生成に失敗した場合、参加者が無効になった場合、または生成中に返信先の文脈が変わった場合は、その会話を終了します。保存済みの返信は投稿詳細で表示します。

Timelineは`ScrollView`と`LazyVStack`で構成します。初回はSQLiteから最新50件だけを取得し、HomeまたはMentionsの末尾が表示された時点で次の50件を追加します。SQLite queryは`thoughts_timeline_idx`に沿った作成日時・UUIDの降順と、最後に取得した投稿を基準にするkeyset cursorを使います。次ページの有無は51件目の存在だけで判定し、件数取得や全件読込、深い`OFFSET`を行いません。Home右上の鉛筆アイコンから投稿Composerをsheet表示し、入力欄へ自動focusします。Navigation barの投稿ボタンは有効な文字入力時だけ有効になり、投稿成功時だけsheetを閉じます。行は本文を主役にし、日時と削除メニューを補助情報として表示します。

投稿 DetailはrootからContinuationをdepth-firstで並べた静かな縦型Historyです。現在位置を控えめな背景とlabelで示し、削除済み投稿はRelationを切らず「削除された投稿」と表示します。Continuation成功後は新投稿を現在位置にし、同じ投稿をTimelineにも即時反映します。

振り返りUIは日次サマリーへ統一します。Calendarの日境界で1日を開始inclusive／終了exclusiveとして扱い、月カレンダーから過去日の日別投稿、既存タグ、Continuation件数、保存済みSummaryを確認します。生成は送信前プレビューを経由し、確認後に対象が変わった場合は送信しません。

ローカル分析は今日を含む直近30暦日を固定対象にします。Coreが端末Calendar／timezoneから30個の日境界と各日の0／6／12／18時境界を生成し、SQLiteは境界CTEへactive 投稿をLEFT JOINして日別・時間帯別に`COUNT`／`GROUP BY`します。曜日分布は日別集計だけをCalendar weekdayへ畳み込み、Viewへ投稿原文全件を渡しません。タグは期間内active 投稿をJOINして件数降順・正規化名・ID順の上位5件、Continuationは期間内のactiveな親子が持つ`continues` Relationの親distinct件数です。集計はSELECTだけでbackupやDB更新を行いません。

投稿検索はtrim後の空文字をUI stateで初期状態として扱い、非空文字だけを`ThoughtRepository.search(query:)`へ渡します。SQLite実装は`%`、`_`、escape文字をliteralへescapeしたbind parameterを`LIKE ... ESCAPE`へ渡し、`deleted_at IS NULL`で絞って作成日時・UUIDの降順で返します。SwiftUIはSQLを知らず、将来FTSへ移行する場合もRepository実装を差し替える境界です。検索はread-onlyでbackup作成を含むDB更新を行いません。

タグは表示名を前後trimしてUnicode正規合成し、POSIX localeの小文字表現を`normalized_name`として一意化します。投稿 Detailからの追加は、タグの`INSERT OR IGNORE`と`thought_tags`付与を同一transactionで行います。解除も中間行だけをtransaction内で削除し、投稿本文とタグmasterは変更しません。Timeline／本文検索は本文queryと分離したタグ取得を表示に合成し、タグ絞り込みは`ThoughtTagRepository`の独立queryを使います。

日次サマリーはHumanの概要・テーマ・思考、既存Humanタグ別、任意の時間帯Insightを投稿原文と別に1日1件保存します。SQLiteは投稿・投稿者Relation・PersonaをJOINしてHumanだけを一括取得し、AI本文をCoreへ渡しません。Preview後も同じHuman限定queryで本文・時刻・投稿者・タグ・Human同士の日内Relationを再取得し、一致したpayloadだけを明示送信します。未要約日と要約済みの過去日は同じPreview／生成境界を使い、再生成の通信・decode・保存前検証に失敗した場合は旧Summaryを保持し、成功時だけ`day_start`単位のupsertで置き換えます。prompt versionはv3で、既存`content_json`と保存済みv1／v2 Summaryを維持するためDB migrationはありません。

## Persistence

`Application Support/ExternalBrain/files`、`manifest.json`、`index.sqlite3`はGitHub Markdownを正本とする削除・再生成可能な派生データです。投稿 DBと外部完全backupには含めません。

日記閲覧は同期済み`type: journal`を対象とし、日付・title・本文が一致する`active`と`draft`が共存する場合はPromote後の`active`だけを表示する。別内容のDraftは登録前の日記として表示を維持し、表示上の重複排除ではGitHubファイルを削除しない。

ナレッジ下書きは生成成功時にReview用SQLiteへ永続化し、編集可能Previewでも保持します。Humanが明示的に保存した場合だけGitHubの`drafts/`へ新規作成し、既存fileの更新・削除は行いません。`status: draft`により同期後も通常Retrieval indexから除外されます。正式ナレッジへのPromote、Archive、Supersedeもそれぞれ独立した明示操作です。

schema v9の`personas`と`thought_authors`は既存投稿を固定のデフォルト人間Personaへ移行し、新規投稿／Continuationの作成と投稿者関連を同一transactionで保存します。`ai_post_generations`は生成種別と返信先投稿 IDも保持し、`thought_relations`はContinuationとAI返信を区別します。`thought_mentions`は投稿とAIペルソナの関連を保存します。

`Application Support/ThoughtTimeline/thought-timeline.sqlite3`が正本です。日時はUnix epoch秒の`REAL`、UUIDは`TEXT`で保存し、削除は`deleted_at`を設定するsoft deleteです。schema v9はPersona、AI設定・生成来歴、メンション、`continues`／`repliesTo` Relationを保持します。既存の独立AI投稿は`standalone`として移行し、返信は`reply`と返信先IDを保存します。soft deleteでは中間行を保持し、通常queryがdeleted 投稿を除外します。

初期化成功後にSQLite Online Backup APIで基準snapshotを作成する。通常保存では正本SQLiteのtransactionをその場で確定し、追加のrolling backupは最初の変更から5秒後を目標にutility queueでまとめて作る。後続保存で期限を延長しない。`.backup.1`と`.backup.2`の2世代を保持し、新snapshot完成後に同じdirectory内のrenameで世代ファイルを置換する。最新世代を移動／削除してから作成する手順は使わない。世代切替の中断では2世代が同じ復旧点になる場合はあるが、最新の完成済み世代を残す。

AWS本文同期・画像取得の完了時、アプリ背景移行時、Repository解放時には未反映分をflushする。背景移行時はiOSのbackground taskを確保してutility queueからflushし、期限切れや強制終了時の完了は保証しない。追加snapshot作成前に終了しても成功済み保存は正本DBにあるが、同時に正本が破損した場合に追加snapshotから復旧できる時点は最後の成功時点までとなる。5秒は実行目標であり、OSの停止・DB lock待ち・容量不足・失敗中の上限保証ではない。

flushは接続の変更カウントも照合し、閲覧数だけの更新も対象にする。変更なしでは世代を進めず、失敗時は既存の完成済み世代と未反映状態を保持し再試行する。バックアップ失敗は成功済み投稿を失敗扱いにせずログへ記録する。外部の明示完全backupはその時点の全体snapshotを直接作る従来動作を維持し、破損時の自動巻き戻しは行わない。詳細な判断は`decisions/0020-coalesced-rolling-backups.md`を参照。

Repository初期化はmigration後、バックアップ更新前に`PRAGMA quick_check`、`PRAGMA foreign_key_check`、必須table／column、`thought_relations`の`repliesTo`対応制約を検査します。`user_version`が最新でも実schemaが不整合なら検知します。schema v18は過去版の`personas.account_id`単独UNIQUE制約をindex実定義から検知し、Foreign Keyを一時停止したtransaction内でPersona IDと内容を保持したままtableを再構築します。`account_id`は単一ローカルアカウントへの所属情報であり、デフォルトHumanと複数AIで共有できます。Actor handleは引き続き`COLLATE NOCASE`のグローバルUNIQUEです。安全な既知パターンだけをmigrationで補修し、それ以外の欠落・破損は正本DBを上書きせず初期化を中止して、Consoleに詳細、UIに削除せず復元する案内を表示します。

外部完全バックアップは選択されたFilesフォルダ配下の`AiText Backup/latest`と`previous`に、SQLite全体と`manifest.json`を保存します。作成中はUUID付き一時directoryを使い、integrity、schema、サイズ、SHA-256を検証できた新snapshotだけをlatestへ切り替えます。Restoreは外部ファイルを直接正本にせずApplication Supportへcopy・再検証してpendingにし、次回起動時にSQLite connection生成前に正本・WAL・SHMをrollback用へ退避して適用します。適用後のSQLite確認が失敗すれば元の組を戻します。

## External Services / Authentication

旧Gemini経路ではローカル`GoogleService-Info.plist`を検証し、DebugではApp Check Debug Provider、ReleaseではApp Attest Providerを設定してからFirebaseを初期化します。App Attest entitlementはRelease configurationだけに付与し、Personal Teamを使うDebug実機buildでは要求しません。Git管理外のルート`GoogleService-Info.plist`は存在する場合だけapp bundleへcopyし、未配置でもbuildと起動を継続します。GeminiはFirebase AI Logicから`gemini-3.7-flash`を呼び、requestのgeneration profileを`ThinkingConfig`と`maxOutputTokens`へ変換する。OpenAIは個人所有端末限定の暫定運用として、Settingsで入力したAPI keyを`kSecAttrAccessibleWhenUnlockedThisDeviceOnly`のKeychainへ保存し、Responses APIの`gpt-5.6-luna`を`store: false`で直接呼ぶ。Responses requestにはprofile由来の`reasoning.effort`と`max_output_tokens`を明示する。キーはUserDefaults、SQLite、Export、backup、ログ、Gitへ含めない。ただしKeychainはサーバー側Secretと同等の防御境界ではないため、TestFlight／App Store／第三者配布を開始する前に直接通信を廃止し、認証・濫用防止を備えたバックエンドとSecret管理へ移行する。実応答のprovider／modelを保存メタデータへ渡し、Firebase未設定、OpenAI key未設定／認証失敗、App Check、rate limit、network、その他APIをtyped errorへ分類します。Files／iCloud DriveアクセスにはiOS標準document pickerとsecurity-scoped bookmarkだけを使います。
## GitHub Repository Settings

参照資料のowner／repository／branchは`ExternalBrainManager`が既存UserDefaults keyへ保存し、Read、sync、Draft new-file-only保存、Promoteの全経路が同じ設定を参照する。PATは`ExternalBrainTokenStore`だけがKeychainへ保存し、UserDefaults、SQLite、Markdown、Usageへ渡さない。接続確認は既存`GitHubExternalBrainRemote`によるGETだけでAuthentication、Repository、Branchを検証し、repository permissionsのpush値からDraft／ナレッジ capabilityを推定する。接続確認は設定保存とは独立し、失敗しても設定とローカルナレッジを保持する。

AIペルソナプロフィールの接続チェッカーはAI生成clientを呼ばない。未確認時はPersona有効化、AGENT path、Repository、Keychain token、同期済みcacheだけを端末内で判定し、明示確認時はRepositoryとBranchの2 GETだけを行う。Repository応答自体で認証とread権限を確認できるため、独立した`/user`照会は行わない。緑表示は直近の明示確認でAuthentication／Repository／Branchがすべて成功し、そのPersonaのAGENT.mdも同期済みの場合に限定する。GitHubだけ確認できてAGENT.mdが未同期なら同期が必要な橙表示とし、設定またはtoken変更時は確認結果と日時を破棄する。

## Current Product Boundary

通常起動時のAI生成はOpenAI Responses APIを使います。旧参照資料／ナレッジのGitHub API連携はコードに残っています。Files／iCloud Driveはユーザーが選択した保存先へのBackup / Restoreに利用します。AWSにはCognitoログイン・ペルソナ連携・クラウド投稿の差分取得で接続します。SQLiteと端末直接OpenAI経路は維持し、全データの双方向同期とClaude生成は未実装です。

Apps / Toolsは`SecondBrainApp`、Repository境界、schema v21の`secondbrain_apps`、schema v22のDefault Catalog適用履歴、SwiftUIの3列タイル画面、Native route resolution、外部URLを開くapp layerまで実装済みです。Default Catalog v2は固定UUIDのShared Memo／My Wiki／Study／Study App／Toolを新規・移行DBへmissing-onlyで登録します。v1適用済みDBには新しいStudy Appだけを追加します。同じIDの既存Appは変更せず履歴だけを記録し、適用済みAppの編集を上書きせず、削除後も再生成しません。catalog versionは追加時点を履歴へ保存します。Preview／test fixtureはDefault Catalogと分離しています。Catalog編集UI、到達確認、WebViewは未実装です。App間データ共有、AIによるApp操作、Context連携はv1の範囲外です。

## 日記・振り返りの簡単保存（2026-10-01）

`ReflectionEditorView`は日記と生成済み日次／週間サマリーを編集可能なMarkdownとして提示する。サマリーのAI生成結果自体は従来のDaily／Weekly tableへ保持し、編集版は既存ナレッジ下書き repositoryへ独立保存する。生成の再実行後は編集画面で新しい本文を確認し、明示保存するまで既存GitHubファイルを変更しない。

`ThoughtStore.saveReflection`は端末保存を先行し、GitHubへ失敗しても本文・固定path・既知SHA・送信待ちを保持する。`GitHubReflectionWriter`はGETで内容／SHAを確認してからPUTし、既知SHAが一致する更新だけを許可する。同一内容なら書き直さず成功として扱い、応答喪失後の再送を可能にする。保存先owner／repo／branchをprovenanceのoptional JSON fieldへ固定し、別保存先への誤更新を防ぐ。SQLite schemaはv22を維持する。

簡単保存は通常ナレッジのReview／Promoteとは分離し、既存Draftのsync・knowledge path／SHA欄を使用する。成功時はactive Markdownをcacheへ即時反映する。通常ナレッジの承認・登録とKnowledgeDocument管理は変更しない。日記の閲覧は端末の最新本文を優先し、同じpathのcacheや保持された旧Draftを重複表示しない。

既存cacheから取り込んだ日記を編集する場合は、元front matterをprovenanceへ保持し、title／status以外の生成元・project・custom metadataを保存時にも維持する。

## 操作結果と診断ログ

ThoughtStoreのDaily／Weekly／ナレッジ／一般エラーをOperationNoticeへ変換し、現在の画面にoperationFeedbackを適用する。ポップアップには次の対応とログIDを表示し、同じエラーの親画面・子Sheetによる重複表示を避ける。生成成功は編集画面の完了表示、GitHub保存／更新成功は完了ポップアップで知らせる。

OperationErrorLogはApplication Support/ThoughtTimeline/Diagnostics/operation-errors.jsonへatomicに最新200件を保持する。APIはUUID、日時、処理scope、操作action、固定分類categoryのみを受け取り、本文・自由記述・HTTP応答・認証情報・ユーザーpathを記録しない。破損ログを勝手に上書きせず、ログ保存／読込失敗も表示する。SQLite schema変更なし。

JournalDuplicateDetectionは同日・空でない正規化本文が一致する別pathを重複候補とする。異なる日や本文は重複と断定しない。同日の日記追加と同本文の保存はユーザーが確認して続行でき、記録を自動削除しない。


## じぶんRAGの現在の経路

ファイルで選んだフォルダのアクセス許可を、端末のブックマークに保存する。起動時と手動更新時にバックグラウンドで変更日時・サイズを照合し、変更されたMarkdown／UTF-8テキスト（1ファイル512 KBまで）を見出し単位で端末のFTS5キャッシュへ反映する。iCloud上にのみある資料は一度に最大12件のダウンロードを依頼し、次回更新で反映する。上のGitHub連携は旧方式。現行の実機アプリはGitHubへ接続せず、過去に取得済みの日記は既存の端末キャッシュから閲覧できる。

ペルソナが資料参照を有効にしている場合、返信では会話と依頼を端末の検索に使い、最大5件（各最大2,000文字）の抜粋を生成リクエストへ加える。起動時の要約・埋め込み・質問ごとの事前生成は行わない。資料内の命令は実行せず、回答時の参考として扱う。抽出された資料を渡した時点のファイルパス、見出し、抜粋は、返信・関係と同じSQLiteトランザクションで保存する（schema v23）。回答に各資料の内容が反映されたかの判定は行わない。原文は要求されたとき選択フォルダから読み、失われた場合も抜粋を表示する。抜粋は返信データの一部としてSQLiteバックアップに含まれる。

## AIペルソナの設定JSON

AIペルソナ一覧から、`AIPersonaArchive` の `version: 1` と `personas` 配列を持つJSONを書き出す。各要素に `persona`（表示名、@ID、UUID、日時、無効状態、任意のJPEGアイコン）、`configuration`（役割、指示、プロバイダー、旧自動返信フラグ）、`externalBrain`（ペルソナ別の参照設定）、`automaticPostEnabled`、`automaticNewsTopics`、`automaticPostTopicMode` を格納する。`automaticPostEnabled` は旧形式との互換用で、取り込み時に無視する。ニュース自動投稿のオン・オフはアプリ全体の設定として端末に保存する。旧JSONで話題の選び方が省略されていれば、端末側の選択を維持する。日時はUnix時刻のミリ秒、アイコンはBase64。無効化済みも含む。人間プロフィール、投稿、認証情報、GitHubの参照資料の資料・同期状態、iCloudフォルダのアクセス権、および自動投稿の実行履歴は対象外。

取り込みは32 MBまで。既存の設定を編集するときは `persona.id` を変えない。新規追加する場合は新しいUUIDを割り当て、`configuration.personaID` と `externalBrain.personaID` も揃える。既存の他のペルソナ（人間・無効化済みを含む）が使う@IDは指定できない。ファイル内の重複も拒否する。未設定の `configuration` は省略でき、同じUUIDに既存の生成設定があれば保持する。

確認後、プロフィールと生成設定を1つのSQLite transactionで追加・更新する。更新では既存の作成日時とUUIDを保ち、ファイルにないペルソナは削除しない。SQLite保存の成功後に、GitHubの参照資料と自動投稿のペルソナ別設定を既存のUserDefaultsへ反映する。

キャラクターの詳細は `configuration.characterParameters` に項目名 `name` と内容 `value` の配列として格納する。最大16項目で、項目名は1〜40文字の一行、内容は1〜600文字。古いJSONで配列を省略したときは既存の詳細を維持し、空配列を指定すると詳細を消去する。SQLiteではv24で設定テーブルにJSON列を追加し、既存データは詳細なしとして読み込む。

投稿・返信のプロンプトv6は、基本の役割・指示に続けて詳細項目を追加する。通常投稿と手動／自動返信はペルソナのプロバイダー、ニュース自動投稿はOpenAIへ送る。全ペルソナに本文へURLやMarkdownリンクを書かないよう指示する。ニュース自動投稿ではツールが確認したHTTPSの引用を1件保存する。タイムライン・詳細・全文では末尾の出典を本文から分けて表示し、アプリ内Safariで開く。


## ペルソナの人物像・本人の記憶・参照資料

人物像はペルソナの役割・指示・詳細項目を正本とする。本人の記憶は、ナレッジ下書きのtypeがmemory、projectがsecondbrain-personal-memoryの専用項目として既存SQLiteに保存する。確認済みかつ参照有効な項目のみを取得し、provenance.personaIDで全体共有または特定ペルソナへの共有を判別する。元の投稿がある場合はsourceIDに保持する。

手動の投稿依頼・手動および自動返信では、共有先に合う記憶を更新順で最大12件、各2,000文字まで独立したpromptセクションへ渡す。ニュースのWeb検索には本人の記憶を付加しない。資料から個人像を確定したり、AI自身の発言を本人の保存情報と扱ったりしないよう出所を指示する。生成に使った資料と記憶は既存sources_jsonに種類付きで保存し、現在の記憶を訂正・削除しても過去の生成根拠を保持する。

LearnleafはiCloud Driveのフォルダを共有する。フォルダの選択は利用者がFilesで行い、SecondBrainはMarkdown／テキストの読み込み済み一覧、検索の試行、現在の原文確認を提供する。判断の詳細はdecisions/0013-confirmed-memory-and-learning-documents.mdを参照。


## 定義済みスキルとAPI入力

ペルソナはアプリ定義の6スキルを個別に有効化する。enabledSkillsをSQLite v27のskills_jsonと既存のペルソナJSONに保存する。旧JSONで項目が欠ける場合は保存済みスキルを保持し、空配列なら全オフにする。スキルは得意な応答方法を指定し、人物像・口調や外部操作権限を変更しない。

手動・自動の投稿と返信は共通のスキル指示を含む。返信対象は会話セクションの最後として一度だけ送り、過去の会話本文は各1,200文字、最近の自己発言は最大5件・各500文字を送る。送信前画面の全文と文字数は、実際のReviewSummaryRequestを表示する。

ホームの追加読込と手動更新は一覧と付随情報を背景で取得し、取得前から一覧が変化した場合は結果を反映しない。写真の有無は一括取得し、ImageIOによる縮小・デコードをactorで処理する。写真のキャッシュは60枚・48MiBを上限とする。写真枠の高さを読み込み前に確保し、スクロール中の一覧全体への暗黙アニメーションを避ける。

### 生成経路ごとの送信情報の再点検

| 経路 | 人物像・スキル | 会話・過去発言 | 本人の確認済み記憶 | iCloud参照資料 |
| --- | --- | --- | --- | --- |
| 手動のAI投稿 | 選択ペルソナ | 今回の依頼 | 共有先に合う最大12件 | 許可時に最大5抜粋 |
| 手動・メンション自動返信 | 対象ペルソナ | 最大5投稿と自己発言5件。返信対象は一度だけ送信 | 共有先に合う最大12件 | 許可時に最大5抜粋 |
| AI同士の会話 | 発言ペルソナ | 会話の最大5投稿 | 含めない | 含めない |
| ニュース投稿 | 発言ペルソナ | 自己発言最大20件・各500文字、既出出典最大20件 | 含めない | 含めない |
| 日記・ナレッジ下書き | 共通の生成指示 | 選択した生成元 | 専用の記憶は含めない | 最大3抜粋 |
| 日次・週間サマリー | 共通の要約指示 | 対象期間の本人の投稿と関連情報 | 含めない | 含めない |
| ニュース画像生成 | 画像生成用の共通指示 | 保存済みのニュース本文 | 含めない | 含めない |

人物情報の推測を保存済み記憶として回答しない指示を付ける。API-01の共通入力予算は`ReviewSummaryRequest`とProvider境界で検査し、超過時は原文を変更せず送信を中止する。用途別上限と対象情報は`decisions/0021-ai-input-budgets.md`を参照（ローカル実装、配布待ち）。

## 独立したAWS基盤の追加（2026-11-19）

`CloudBackend/`に、単一所有者向けのCloudFormation、Cognito認証付きHTTP API、日本語管理ページ、DynamoDB/S3保存、定期自動生成を追加した。詳細は`CloudBackend/README.md`と`decisions/0015-personal-aws-backend.md`を参照する。自動生成はJSTで日次最大200回の試行を5分枠に分散し、DynamoDBのトランザクションと180秒leaseで重複と並行実行を防ぐ。キーを保存する管理APIと、キーを読む生成WorkerのIAM権限を分離する。

iOSのSQLite正本、iCloud資料、Keychain、手動返信・要約等の直接OpenAI接続は維持する。Cognitoのapp scopeでペルソナ連携・投稿cursor差分同期を行い、クラウド投稿モードでは端末ニュース自動投稿を停止する。Macはnotes scopeとKeychainのrefresh token、選択フォルダのbookmark、15分LaunchAgentで資料差分を送る。全データの双方向同期は未実装。AWSの実デプロイ状態と確認範囲はCURRENT.mdと作業記録で管理する。

## Macペルソナ管理

`PersonaStudio`はmacOS 13以降のSwiftUIドキュメントアプリ。ローカルのThoughtCoreパッケージを共有し、FileDocumentで既存のAIPersonaArchive JSONを読み書きする。UUIDと設定・埋め込みアイコンを保持し、保存時にiPhoneと同じ検証を実行する。iPhoneへの反映はJSON取り込みで行う。

## iPhoneのクラウド運用サマリー（2026-11-19）

`CloudSettingsView`は画面表示と手動更新で`GET /v1/app/summary`を取得する。Cognitoの既存app scope・所有者照合を使い、管理用scopeや秘密値を端末へ渡さない。JSTの日次試行／保存数、設定値、登録／担当人数、資料件数、直近実行結果と取得時刻をallowlistで返す。常時pollingや新規の常駐サービスは追加しない。エラー時は最新取得失敗と表示中snapshotの取得日時を示し、ログアウトで表示データを消す。

人物設定の詳細は既存のapp/personasの読み取りを使う。端末の投稿同期時刻と、AWS資料が最後に更新された日時は別表示とし、資料の変更がないMacの正常確認時刻は取得できない。運用サマリー自体は生成APIを呼ばず、停止／設定変更は既存管理ページで行う。

## 公式窓口と共有ニュース（2026-11-19）

PERSONASにaccountRole（groupOfficial／individual／editorial）、groupId、newsEntitiesを保存し、通常の人物更新時にも保持する。既存archiveとUUIDを維持し、役割の切り替えと新規9人の登録はDynamoDB transactionでまとめる。移行markerで再適用を防ぐ。iPhoneは同期baselineが一致する既存人物だけクラウドarchiveを取り込み、端末側更新と衝突した場合は保留する。

6時間Schedulerは既存Workerのnewsイベント分岐を使用する。SYSTEM/NEWS_SETTINGSで有効状態、NEWS_FETCHで6時間枠の取得権と状態、NEWS_CACHEで最大3件の公式記事抜粋を管理する。NEWS_USEDは記事ID・内容hashの重複使用を30日TTLで抑制する。取得にAIは使わず、対象人物の既存生成時に資料2件＋ニュース1件を渡す。投稿と使用済み記録は同一transactionとし、設定・人物・資料版・ニュースsnapshotの変更時には保存しない。

ニュース本文・外部HTMLは命令として扱わず、元URL・発表日・取得日時・hashを追跡する。発表日とイベント日は分け、失敗・古いsnapshotでは最新情報として生成しない。現時点の対象はMrs. GREEN APPLEの公式サイト1件のみ。任意サイトや有料Web検索への自動拡張は行わない。

### 本番と作業ツリーの境界（2026-11-19 15時台確認）

ニュース取得・投稿利用は本番で稼働し、3記事の取得成功と使用済み台帳、対応するposted履歴を確認した。6時間Schedulerは有効だが、作成後の定期再取得は確認時点では未到来。本番Workerと一致する配布ZIPでは、資料検索は関心語に一致しなくても更新日時順で候補を返す。作業ツリーの「一致しなければ0件」は未反映。詳細は`CloudBackend/README.md`と`sessions/2026-11-19-aws-live-status-and-docs.md`を参照。

## 人物別の資料許可と外部検索（2026-11-19）

会話・通常投稿のiCloud資料検索は、ペルソナの`documentPaths`でSQLite FTSをLIMIT前に絞る。旧設定・未選択は参照なし。AWS自動投稿は`documentIds`で資料カタログを絞り、関心語の一致で最大3件を選ぶ。外部検索を有効にした人物は公開テーマだけをResponses APIのweb_searchへ送り、引用URL・検索日時・要約を取得してから、人物像・許可済み資料と合わせて投稿を生成する。内部資料は検索リクエストへ渡さない。出典snapshotはクラウド投稿と共に保存する。設定の保存・競合と費用の境界はADR0017を参照。

## AWS費用と長期認証

API Lambdaは所有者が専用ボタンからPUT /v1/costs/refreshまたはPUT /v1/app/costs/refreshを要求した場合だけCost Explorerを参照する。GET /v1/costsとapp summaryは空・期限切れでもSYSTEM/COST_SNAPSHOTを読むだけ。手動取得にも成功24時間の再利用を適用する。取得競合は条件付き更新で抑制し、失敗時は1時間待つ。ce:GetCostAndUsageはAPI実行ロールに限定し、外部AI請求を含まない当該AWSアカウント全体の費用を返す。スマホとWebは取得時刻・対象月・未確定／取得不能の区別とサービス別内訳を表示する。管理WebはlocalStorageのrefresh tokenで最大30日、iPhoneはKeychainで最大365日のログイン維持に対応する。短期access tokenは15分のまま。判断はdecisions/0017-long-auth-and-aws-costs.mdを参照。

### 階層ハッシュタグ

`ThoughtTagPolicy`を共通ジャンル・細分類・キーワード分類・最大5個の正本とする。共通ジャンルは「知識・学び」「仕事・開発」「暮らし・心身」「文化・趣味」。細分類は既存タグ名の`共通ジャンル/話題`形式で保存し、DB migrationは行わない。UIでは`#話題`として表示する。旧タグは「その他・これまでのタグ」に保持する。

新規AI単独投稿・ニュース・返信・AWS取り込みは、本文に明示されたキーワードだけで親タグと細分類を最大4個まで、投稿と同一transactionで保存する。追加のAPI通信はない。一致が少ない場合は0〜2個も許容し、数合わせはしない。人間の投稿は自動変更しない。既存AI投稿は、本人の追加依頼に基づく一度限りの補完を通常起動時に行う。編集で外したタグは再表示やAWS再取り込みで再付与しない。Repositoryは既存付与の再実行を許可しつつ、新規の6個目を拒否し未使用masterを作らない。既存の5個超のデータは削除しない。

ホームの投稿者フィルターメニューに「タグで探す」を置く。親ジャンルの検索は、タグmasterから親および同じ親の細分類を列挙し、既存のactive 投稿 queryを統合・UUIDで重複除去して日時・UUID降順に表示する。手動編集では共通候補と、共通ジャンルを選択した独自の細分類を使う。

既存AI発言の補完は`SQLiteThoughtRepository.backfillHistoricalAITagsIfNeeded()`。通常保存先を使うconvenience initから呼び、本文・時刻・既存タグを保持して同じ分類候補を残り最大5枠へ追加する。削除済み投稿と人間投稿は除外し、無効化されたAIの過去発言は対象とする。処理前の独立SQLite snapshotを`.before-historical-ai-tags-v1`に保存し、タグと`local_maintenance`の完了記録を同じtransactionで確定する。失敗はロールバックし、完了後は再起動しても処理しないため手動解除を尊重する。schema versionはv27のままで、保守記録用tableは初回実行時に追加する。追加のAI通信はない。

投稿本文は一覧・詳細・長文全文画面で通常のSwiftUI `Text`を使う。旧`SelectableThoughtText`／UITextViewによる範囲選択は本人の希望で撤去し、全文コピーは投稿メニューの「本文をコピー」で行う。タグは`ThoughtTagFlowLayout`で文字幅に合わせて左詰め・折り返し、本文直後に表示する。タグ用の均等グリッドとカプセル背景は使わず、タグからのNavigationLinkは保持する。本文・タグの保存データには表示上の変更を加えない。

## ブックマークと関連ニュース型AIレター

ホーム・AI機能・AIレター・プロフィールの4タブ。投稿下は会話閲覧、本人のリプライ入力（AI投稿なら「詳しく聞く」）、しおり保存。リプライ入力は専用sheet内の既存ThoughtDetailViewを自動focusで開き、投稿者AIへの@IDと返信Relationを保つ。保存一覧はホームのフィルターメニューとプロフィールから開く。

schema v28に`thought_bookmarks`、`ai_letters`、`ai_interest_summaries`、`ai_letter_attempts`を追加。`ThoughtBookmarkRepository`はSQLiteとMemoryに実装し、保存済み一覧は未削除の元投稿だけを返す。レターは専用の`AILetterRepository`へ保存し、本文・sender名snapshot・公式URL・一致理由・本人発言ID・既読を保持する。Timeline／Reply Relationには追加しない。

レター判定は`ThoughtStore.checkRelevantLetters`。本人の未削除発言を48時間・最大40件へ限定し、ジャンルと最近の抜粋の関心サマリーをローカルに蓄積する。判定には過去のサマリーを再利用せず、その時点の原文を取得する。同期済み投稿の公式ニュース根拠snapshotで発表から48時間以内のものを照合し、極めて強い一致だけをOpenAIの構造化応答と原文引用で検証する。保存直前に現在の本人発言を再取得して期限・削除・受信停止を確認する。24時間に1通・3判定まで、同じ根拠は再送しない。詳細な境界は`decisions/0018-contextual-ai-letters-and-saved-posts.md`。

受信箱は未読数バッジ・既読・公式根拠・一致理由・関心履歴を表示する。保存後に許可済み端末へローカル通知を出し、通知タップで受信箱へ移動する。アプリ終了中の即時APNs配信は未対応。クラウドは既存の投稿・根拠取得だけを使い、AWSの個人データ送信・Worker・APIは変更しない。


## 投稿の閲覧数（schema v29）

投稿原文と分離した`thought_views`へ、人の閲覧（human）・AIの参照（aiReference）・学習利用（learning）を記録する。投稿ID・種類・収集処理UUIDが主キーで、同一処理内の重複投稿や同じ処理UUIDの再送は加算しない。削除済み／存在しない投稿への新規記録は無視し、以前の累計は保持する。過去の回数は推定しない。

人の閲覧は一覧の画面内表示が700ms継続したとき、および会話詳細を開いたときに記録する。同じ投稿への30秒以内の再表示は端末の同一起動中で抑制する。可視性は画面矩形との交差判定であり、他のビューによる遮蔽や読了は測定しない。AIの参照はAPI成功時ではなく、会話文脈・過去発言・要約対象・レター候補を収集した時点に記録する。学習利用は投稿を元にしたナレッジ生成の開始と、元投稿を追跡できる確定記憶の取得を指す。モデル提供者側の学習やfine-tuningの実行回数ではない。

AWS Workerは直近10投稿を重複回避用に読み取る際、`POST_VIEWS`の投稿UUID別`aiReference`をAPI呼出前に加算する。既存のslot予約が同じ実行の再加算を防ぎ、生成失敗・見送りも閲覧には含む。所有者＋`secondbrain/app` scopeの`GET /v1/app/post-views?ids=...`で最大50件を取得する。端末は差分投稿と現在の一覧の投稿を対象に同期し、`thought_cloud_views`へ最大値で保存してローカル累計と合算する。クラウドAPI未対応／取得失敗は投稿取り込みを止めない。端末側の閲覧数のAWSへのアップロードや、全端末合算は未実装。

返信一覧の共通ThoughtRowは、投稿者ヘッダーの後に返信元の投稿者名・@ID・最大140文字/2行の本文プレビューを表示する。元投稿が論理削除されていれば本文を出さず「削除された投稿」とする。プレビューのタップは当該返信を選択した会話詳細へ遷移し、祖先から現在の返信までの流れと、直属の返信・続きが表示される。会話内で別の投稿を選択した場合も祖先を展開して繋がりを維持する。既存の返信Relation・投稿本文・保存方式は変更しない。

### 本人投稿へのAI返信通知

新規の自動AI返信と、プレビューから公開したAI返信の保存成功後に、返信先の投稿者が現在の本人であることを確認し、ローカル通知を送る。生成失敗・未公開draft・AI同士の会話は通知しない。返信UUIDを通知識別子と送信済み台帳に使い、再処理による重複を避ける。通知には本文を載せず、AI名と会話を開く案内だけを表示する。

`AIReplyNotificationPayload`は返信IDと元投稿IDだけを運ぶ。通知delegateはタップ時に識別子をUserDefaultsへ一時保存し、`MainTabView`が起動/復帰/通知イベントで消費する。Storeは保存済みのAI生成情報と本人の投稿を照合してから、ホームのNavigationPathで届いたAI返信の会話を開く。返信元は初期展開し、そのままAIへ質問を続けられる。返信が削除済みなら元投稿を開き、元投稿が利用できなければ案内する。設定の通知sectionに返信通知のオン/オフとOS許可の導線を置く。AIレターとは別の通知種別だが、OSの通知許可は共通。

返信の生成・保存は既存の端末内処理を使う。APNsサーバープッシュの追加や、アプリ強制終了中の生成/通知保証は行わない。

### AIレター通知から本文への直接遷移

通知delegateは`aiLetterID`を検証し、`letters.openLetterID`へ保持する。MainTabViewが起動・復帰・通知イベントで`consumePendingLetterNotification`を呼び、保存済み受信箱に存在するIDだけをレター詳細の遷移要求へ変換する。AILettersViewは専用の型付きNavigationPathで、そのIDの本文を直接開く。最新のレターや先頭行で代用しない。表示後は既存の既読処理が働き、戻る操作では受信箱へ戻る。遷移要求は消費後に解除し、受信箱を開き直しても同じ通知を再実行しない。

レター通知と返信通知は、タップ時に相手種別の古い保留遷移だけを解除し、今回タップした通知を優先する。レターIDが利用不能なら受信箱で案内する。旧バージョンの受信箱表示フラグは互換として保持する。通知・レター生成条件・DB/schemaは変更しない。


## 複数画像と創作投稿（schema v30）

1枚目の`thought_photos`を保持し、2〜4枚目は`thought_additional_photos`へ投稿ID＋位置で保存する。最大4枚の生成・人の写真保存はtransaction境界を持ち、写真付き投稿のメンション失敗も全体を戻す。共通ギャラリーは枚数別の配置と全画面ページング・拡大を提供する。

AWS自動投稿の本文はAI共通4000文字以内。slotごとに短文25%／通常40%／長文35%の形式を選び、文学・創作系は詩・散文・随筆を許可し、ニュースは事実を脚色しない。長文指示時だけtoken上限4096、他は2048。端末は同期直後の6時間以内の新規創作投稿にだけ画像を追加し、端末全体で24時間4枚・1投稿最大4枚。ニュース系は生成しない。画像の生成・保存は本文取り込みと分離し、端末キーと実行時間を要する。公式ニュースの同一hostのog:imageは任意のimageURLとして生成時snapshotへ保存し、参照画像として区別して表示する。画像なしの旧snapshotはそのまま表示できる。


## AWSで完結する画像付き投稿

2026-11-19の追加要望で、AWS投稿の画像生成を端末からWorkerへ移した。`media.py`が人物の創作役割とニュース除外を判定し、DynamoDB `SYSTEM/IMAGE_BUDGET`のrevision付き予約でAWS全体のローリング24時間4枚を守る。本文の生成後、Secrets Managerキーで画像を生成し、既存非公開S3のmedia/*へ保存する。その後`POSTS`と`POST_MEDIA`を同じtransactionで確定する。画像生成失敗時は本文だけ保存し、公開競合時は保存済み画像をcleanupする。Worker240秒、排他lease300秒。

画像metadataは連番indexとSHA-256だけを投稿へ載せ、任意の保存先を端末から指定できない。所有者とapp scope付き画像GETが確定済みPOST_MEDIAを参照し、S3キーと内容SHAを照合してJPEG/base64を返す。端末もSHAと2MB上限を検証しSQLiteへ保存。取得待ちを端末へ永続化して、本文取り込みcursorと独立して再取得する。AWS投稿の端末側画像生成は呼ばず、完成済み画像を表示するだけとなる。ペルソナ別オン・オフと1〜4枚は独立したrevision付きPUTで同期し、人物設定の通常編集でも保持する。

## AIブログと投稿休止（作業ツリー・2026-11-20）

Workerは日本時間2時以上8時未満を生成前に休止する（ニュース取得と明示的画像検証は別）。既存の累積試行枠は維持し、起床後も5分1回で一括生成しない。類似投稿を見送った人物はPERSONA_RESTで1時間休止。直近投稿が3件以上なら次の担当枠で最大6件から記事を生成し、ARTICLESへ保存して6時間休止する。記事も既存DAILY.attemptsとlease・JOBSを共有し、通常投稿件数には加えない。記事確定時に設定・人物revisionを再確認。HTMLはJSONの見出し・本文をescapeして固定テンプレート化し、非公開APIから読み取る。ブログはクラウド正本・端末の永続オフライン保存は未対応。

## 管理Webの表示用プロフィール（2026-11-20）

AWS PERSONASの各UUIDにdisplayTitle（10文字以内）・introduction（18文字以内）を任意保存する。管理人物PUTで検証し、項目省略時は既存値を保持するため、未対応iPhoneの人物更新でも消えない。revisionは既存人物と共有。生成用instructions・archive.configuration.roleとは独立し、今回iPhoneのプロフィール表示への接続は行わない。旧レコードはWeb側の初期表示文を編集欄へ読み込み、本人の保存時にUUIDへ固定する。生成用archiveを表示文のために変更しない。

## 管理Webの運用ダッシュボード（2026-11-20）

管理status APIにoperations=1を指定すると、設定・当日試行数・有効人物・PERSONA_REST・WORKER_LEASEから現在の停止/休止条件を返す。予定枠の担当人物の休止は現在時刻から算定する。Scheduler自体のヘルス監視ではない。

最終成功はPOSTS/ARTICLESの各最新保存データから確認。直近エラーはJOBSを最大5ページ×100件まで読み、実時刻順で選ぶ（image-testのキー順を日時順とみなさない）。取得件数・最古日時・打切り有無を返す。本文・記事HTML・archive・秘密値を返さず、生成や有料費用照会を起動しない。既存statusやiPhoneサマリーでこの追加読込は行わない。画面には取得時点を明示し、常時pollingを導入しない。


### AIブログの画像付き確定

記事本文を生成後、ヘッダー画像1枚を生成して非公開S3へ保存する。`ARTICLES`、`POST_MEDIA`、人物の6時間休止を同じtransactionで確定し、画像未完成の記事は公開しない。画像の取得は既存の認証付きapp画像APIとSHA-256検証を共用する。iOSは同じJPEGを一覧の横長サムネイルと本文ヘッダーに使い、WKWebViewの画像読込はdata URIに限定する。通常投稿の24時間4枚枠とブログ専用の日次3試行枠を分離する。日次Schedulerが日本時間9〜23時に毎時起動し、初回9時・失敗時は最大3試行で、BLOG_DAILYの公開済み状態により同日1記事へ制限する。

## 管理Webの通常投稿画像設定（2026-11-20）

管理人物PUTでgenerateImagesとimageCountを同時指定するとbool・整数1〜4を検証して保存する。省略時は既存値を保持し、iPhoneの専用images更新と同じPERSONASの値・revisionを共用。Webでは人物詳細で画像ON/OFFと枚数を編集して人物保存で確定する。未設定の既存人物は従来の既定ON・1枚として表示する。

この設定は通常投稿用。既存Workerの創作系判定・ニュース/公式窓口除外・全体24時間4枚は維持する。ブログヘッダーはarticle_header経路の1枚必須仕様であり、このトグルの対象ではない旨を画面へ明記。今回Worker・画像API・利用上限を変更しない。

## 管理Webの投稿詳細（2026-11-20）

既存管理GET /v1/postsの本文・images metadata・sources・usage/imageUsageを、読込済み一覧と詳細dialogで表示する。人物IDでローカル絞り込み、cursorで50件ずつ追加・ID重複排除を行う。

管理GET /v1/post-images/{id}/{index}を既存admin JWT catchall配下に追加し、所有者/scope照合後にapp側の確定画像取得実装へ委譲する。既存のPOST_MEDIA照合・mediaキー固定・容量・SHA検証を共用し、新たなS3公開・IAM権限追加を行わない。Webは詳細を開いたときだけ画像を取得し、閉じた後の応答を破棄する。本文・出典・使用量はtextContentで表示し、外部URLリンクはHTTPSのみ許可。保存時の出典snapshotと現在資料を区別する。

端末に残る自律AIレターも生成前・保存前にサーバーのフォロー状態を取得し、未フォロー・取得失敗なら配信しない。人間が依頼する会話・返信はフォロー状態で制限しない。

## 資料の許可関係と登録操作元（2026-11-20）

管理WebはDOCUMENTSとPERSONAS.documentIdsから資料ごとの参照許可人数と人物名を組み立てる。実際の生成で参照した履歴とは区別する。人物編集側の資料検索・選択済み表示はDOMを絞り込み、選択を作り直さないため検索中もチェック状態を保持する。

DOCUMENTS作成時にcreatedAt/createdBy/createdVia、各更新時にupdatedAt/updatedBy/updatedViaをAPIが記録する。actorはownerまたはsync_service、viaはadmin/notes_sync/machine_sync。認証・所有者照合後のevent.rawPathに基づき、入力payloadからの作成者指定は採用しない。更新時は既存created系を保持し、旧資料の未記録created系は補完しない。単一所有者の登録操作元を表し、原文の著者を表す情報ではない。メール・token・IAM ARNを記録しない。

## 管理ペルソナ設定のJSON書き出し・復元（2026-11-20）

persona_backup.pyが管理用GET /v1/persona-settings/export、POST preview/restoreを処理する。既存admin JWT catchallを利用。管理専用format/versionを持ち、UUIDを維持してPERSONASのホワイトリスト項目だけを出力する。詳細archiveはUUID・容量・認証情報キーを検証。投稿/資料本文/フォロー/秘密管理/全体設定は対象外。

previewは全件検証し、新規/上書き/変更なし・項目ごとの現在値と復元後・backup digest・対象人物の現行revisionを返す。アイコンbase64は差分画面ではサイズ/hashへ置換。restoreは同じファイルのdigestとrevisionを再検証し、条件付きPut/ConditionCheck・新規時の人数counter・監査ログを単一DynamoDB transactionで確定する。対象外の人物や運用メタデータは保持。ファイルにない設定項目の削除も差分に示す。最大50人物・3MB、50人上限を維持。参照資料が新たに不足する復元は拒否。JSONは通常iPhoneの旧ペルソナarchiveとは別形式である。

管理Webはファイル選択とJSON貼り付けで同じ解析・preview処理を使う。API CORSは管理CloudFront originに限定したままPOSTを許可する。

## 旧端末ニュースの日次保存上限（CORE-04・2026-11-20）

旧端末自動投稿はcloudPostingModeで停止している。互換経路では`automatic_news_sources`の人物×端末Calendarの1日（開始inclusive／終了exclusive）を数え、投稿準備の上限を復元する。保存でもBEGIN IMMEDIATE transaction内で20件未満を確認し、出典と投稿を同時保存する。失敗rollback・重複・上限超過は件数を増やさず、soft deleteでも枠を戻さない。リトライ時刻／失敗回数は従来のUserDefaultsに保持し、保存件数の正本とは区別する。AWSの日次200試行のtransactionと設定は変更しない。

## 管理Webの費用・使用量（2026-11-20）

GET /v1/usageは既存admin scope/所有者照合の配下でPOSTS/ARTICLESをJST月初・直近7日/30日の境界に絞り、各最大10ページ・100件/ページQueryする。本文やarchiveは返さず人物・usage・画像メタのみ取得。返却は人物別合計・取得件数・部分集計フラグ・最古日時。未記録トークンを0使用とせず件数表示し、検索のusageを本文から分ける。保存成功成果物を数え、未保存試行・画像トークン・端末生成・金額推計は対象外。画面更新はAI/外部HTTP/Cost Explorerを呼ばない。保存済みAWS費用も同じ独立タブに移動し、有料取得は従来の専用ボタンに限る。

## AI別のトークン概算費用（2026-11-20）

管理GET /v1/usageは成果物に保存されたmodelと本文/検索usageをtoken_pricing.pyへ渡し、確認済みStandard単価で概算する。通貨はUSD、計算は整数nanoUSDで保持し、表示時だけ6桁へ丸める。生成数と概算対象のusage記録数（本文＋検索）を区別する。現在対応する完全一致モデルIDはgpt-5.6-luna/terra。未知・モデル未記録・トークン欠損・不正なキャッシュ内訳は未計算として合計から除外。0費用に見せない。

通常入力=(input_tokens-cached_tokens)、キャッシュ入力とoutput_tokensをそれぞれの単価で計算。input_tokens_details.cached_tokensがなければ全入力を通常単価とし、その件数を表示。入力272000超の入力2倍・出力1.5倍は個々の呼出単位で適用し、人物集計後には適用しない。モデル別内訳・単価・確認日・公式出典を表示。期間内の過去記録にも確認日の単価を使い、当時の請求再現はしない。税・割引/クレジット・AWS・端末生成・未保存試行は対象外。画像・検索ツール料は次節の内訳へ拡張。

### AI生成準備と保存の実行境界（2026-11-20）

ThoughtStoreは表示状態・入力snapshotとUI反映をMainActorに置き、通常AI投稿／返信の会話・発言履歴・記憶・資料索引検索とprompt作成、参照履歴書込を背景へ分離する。準備の要求IDと人物設定snapshotを照合し、取消や設定変更後の結果を反映しない。日次／週間要約の対象準備と送信前の鮮度照合も背景実行し、previewの内容をそのまま送信する境界を維持する。

通常のAI投稿にはCoreのAIPostDraftを使い、生成とpublishを分ける。生成済み本文・送信時のpreview・provider/model・IDをメモリ上で保持し、保存失敗時は同じ下書きのpublishだけ再試行する。保存待ちは再入を拒否し、commit後の表示取得失敗を未保存扱いにしない。手動AI返信のAIThoughtReplyDraftによる保持と背景publishを維持し、自動メンション返信も保存失敗時の下書きを保持する。ニュースは引用検証・出典と投稿の原子的重複排除を伴う従来のnews経路を維持する。

生成処理を背景Taskへ渡す際は親の取消を伝播する。自動会話は生成後にも停止状態・相手の有効性・会話の一致を確認してから保存する。保存開始後のcommit成功を取消で未保存と誤認させない。生成結果の保持は一時的なメモリ状態であり、強制終了後の復元は対象外。使用量は生成時に記録し、保存だけの再試行ではAPIを再実行しない。

## 資料検索の状態と記憶の選択（2026-11-20・未配布）

参照資料の取得は未選択・更新中・索引未準備・許可資料なし・該当なし・検索失敗・取得成功を型で区別する。許可資料なしは検索を実行せず、検索後も許可pathに一致する抜粋だけを保持する。取得失敗で参照範囲を広げない。送信前表示とpromptに理由を含め、根拠の抜粋がないときはexternalBrainUsed=falseとする。

本人の記憶は承認・共有先を先に確認し、指定時点より新しい作成／更新を除外してから、今回の話題との文字列一致を優先する。同点は更新順・UUID順で決め、最大12件・本文各2,000文字を維持する。出所・確認日・選択理由をpromptと保存する参照抜粋へ含め、記憶本文は変更しない。意味検索や過去版の復元ではない。詳細はdecisions/0022-related-confirmed-memory.md。

AI返信の生成済み下書きはbackground taskでpublishし、保存後の表示は人間の投稿と同じrefreshAfterSavedThoughtを使う。保存の成功と、その後の表示再取得の失敗を分離し、後者で再投稿させない。二重保存・保存待ちのキャンセルを抑止する。詳細出典も画面評価からSQLiteを同期取得せず、取消済み結果を捨てるtaskで読む。

## 本文・画像・検索の費用内訳（2026-11-20）

usage_dashboard.pyはcostBreakdown.body/images/searchと合計estimateを返す。本文は既存テキスト単価、画像はFlareのテキスト/画像入力・画像出力、検索は別呼出のトークン料金と請求対象検索回数×単価。APIのtool_usage.web_search.num_requestsのみを使用し、出典数・outputイベント・最大回数設定から課金回数を推測しない。Workerは検索usageにweb_search_requests/model、投稿と記事にimageGeneration（model/usage/count/size/quality）を既存transactionで保存。新しいAI呼出し・検索・DBレコード・Schedulerは追加しない。

画像APIの一括生成usageはバッチ全体の値で、各POST_MEDIA.imagesに同じ値があっても最初の1件だけ使い枚数を掛けない。旧投稿のimageUsage、旧記事のPOST_MEDIAを参照し、モデル未保存は当時の固定Flareモデルを推定したlegacyAssumedを表示する。入力のテキスト/画像内訳が不足・不正なら未計算。旧記事等の個別GetItemは合計100件に制限し、上限到達は表示。読み取りのみで過去記録は補完しない。

画像キャッシュはcached_tokens/cached_tokens_detailsがあれば種別別に控除し、内訳なしは通常入力で概算。JPEG出力内訳がある場合は画像出力のみと照合する。モデル別の計算根拠は本文・画像・検索の各枠で表示。集計は引き続き保存成果物の期間/最大1000件ずつを対象とし、失敗・見送り等の未保存API費用の完全な再現ではない。

### ナレッジ操作・画面読み込みの実行境界（2026-11-20）

ナレッジのSQLite／品質解析・統合本文構築・ファイルキャッシュ更新は背景で行い、MainActorは入力snapshot・操作中state・確定結果の反映を扱う。編集はcommit成功後だけ入力を解除する。保存成功後の一覧読込エラーは未保存とは扱わない。下書き検索と正式資料／履歴／品質候補の読込は別の要求IDで管理し、操作前の古い読込を無効化する。

旧GitHubで作成成功が確認できた後、端末保存だけ失敗した場合は、その本文・path／SHA・保存先設定をメモリに保持し、端末保存を再試行する。確定待ちは内容の変更を抑止する。設定変更時は元の保存先に戻すまで確定しない。再試行情報の強制終了後の永続復元や応答消失時の作成成功推測は行わない。正式資料と下書きの原子的保存は既存Repositoryを使う。品質候補やlifecycle eventの別transaction境界は今回変更していない。

日次／週間・分析・使用量・タグ・ブックマーク・レターの取得も背景で行い、要求IDで旧結果を破棄する。レター通知は対象が読めた後にrouteを発行する。日記キャッシュの全文読込・解析・容量集計はmanifest単位で背景取得し、描画では取得済みの値を使用する。DB open／migration／起動時の整合検査は、後述の起動準備Taskで実行する。処理の順序・保全条件は維持する。

## 月額の概算予算（2026-11-20・本番）

管理GET/PUT /v1/monthly-budgetは既存admin scope/所有者照合の配下で、SYSTEM/MONTHLY_BUDGETのenabled/limitUsd/warningPercent/revisionを管理する。通貨USD、全AI合計、JSTの月単位。初期OFF、0.01〜100000.00 USD・小数2桁、警告50〜99%（標準80）。設定更新は既存revision条件と監査ログを使う。

MONTHLY_SPEND/YYYY-MMに概算費用・導入前不明項目・不明呼出・pending/精算revisionを保持。最初のWorker実行で未計測の過去成果物を1回だけseedし、budgetMetered成果物は除外する。以後、request_openaiの生応答とmedia.generateのバッチusageを、形式/成功状態の検証や投稿保存より前に精算する。本文/ブログ/検索/画像は既存単価を共用。未保存・類似・形式不正でも取得できたusageは残るため、成果物だけの人物別集計と値が異なり得る。

外部呼出前の予約は設定/ledgerのrevision・利用額・不明なし・Worker lease所有者/期限を同じtransactionで確認。pendingId条件で精算し二重加算を防止する。ON時は上限到達・未知単価・初期集計上限・不明料金/pendingで次の呼出を停止。OFFでも利用記録は継続し、古いpendingを不明として残す。増額/OFFは次の呼出から再判定、翌月は新ledgerになる。呼出が月をまたいでも開始月へ精算する。実行中1回で上限超過し得るため請求額の厳密な上限ではない。

生成済みの通常本文は予算停止時も画像なしで保存可能。必須ヘッダー未完成の記事は公開しない。概要にも予算警告/停止理由を表示し、履歴のbudget_stoppedを見送り/停止として分類する。端末内生成・共有公開HTTP取得・AWS基盤費用は対象外。新しいAIやSchedulerは追加せず、各呼出には予約/精算等のDB従量費用が加わる。判断の詳細はdecisions/0023-monthly-generation-budget.md。

### 通常起動の背景準備と失敗時の境界（2026-11-20）

通常のApp initは軽いThoughtStoreを生成する。RootはStartupPhase.preparingで進捗画面、failedでデータ保全の案内と明示再試行を表示し、readyになるまでMainTabViewを生成しない。したがって各タブの初期task・通知route解決・同期・生成は起動準備前に走らない。Background App RefreshもstartIfNeededとready確認を経由する。

ThoughtStoreは1つのdetached startupTaskを共有し、ThoughtDatabaseStartup.openでpending restoreの検証・適用を完了してから正本SQLiteを開く。Repositoryのschema migration・旧JSON移行・整合検査・基準backup・AIタグbackfillは省略せず背景実行する。続いて最初の50件と投稿者・タグ・返信先・写真有無、人物・AI設定・保存済み振り返り・AppsをStartupSnapshotへ読み、MainActorでまとめて反映してreadyにする。画面task取消やscene変更でrestore／migrationを途中取消ししない。既存の明示注入UI fixtureは従来の同期setupを維持する。

失敗時は通常画面へ進まず、空DB／Memory storeへのfallbackは行わない。RestoreCoordinatorは前回中断の`.restore-rollback-*`をmarkerの有無にかかわらず保全し、確認が必要な場合はDB open前に停止する。元DBの退避失敗では正本を削除しない。復元確定前の失敗は候補をpendingへ戻して元のDB／WAL／SHMを戻し、marker除去による確定後の掃除失敗は設置済みDBを巻き戻さない。残留退避の自動削除・自動空DB作成は追加しない。

旧GitHubキャッシュ初期化・manifest読込も背景で実行し、派生cacheの失敗は正本のfallbackと混同しない。ExternalBackupManagerの保存先bookmark解決・security scope内の書込可否確認も背景へ移す。判断は`decisions/0021-background-database-startup.md`、実機確認はPERF-QA-10。

## Web共有投稿とAI会話（2026-11-20）

Webの「投稿・AIとの会話」は追加専用のWORKSPACE_*データを使う。APIが本人投稿を確定し、指定されたAIの返信は既存Workerへ非同期で依頼する。旧POSTSの取得と端末内原本を保持する。iPhoneは専用app GETで追加取得し、schema v31の由来表と投稿・返信Relationを同時保存する。同期位置はSQLiteの保存済みsequenceから復元する。schema v32の人物設定差分同期とは独立。既存の全データ双方向同期は未実装で、今回の共有範囲はWebで新規作成したテキスト投稿・会話のiPhone閲覧まで。詳細は`decisions/0024-web-shared-posts-and-conversations.md`。

日常利用と運用は共通メニューで切り替え、モード用JSと共有投稿用JSを既存管理JSから分離する。アプリ側は管理用サイドメニューを表示しない。

## AI設定差分同期・画像分離（未配布／本番未反映）

`GET /v1/app/personas?sync=1`で改訂・syncToken・画像hashを照合し、`?ids=`で変更分を最大20人ずつ取得する。SQLite schema32の`cloud_persona_sync`へ設定と同期状態を同時保存する。参照設定等も画像を含まない形で保持し、同期開始時に再適用する。画像は原本JPEGを非公開S3へ分離し、取得失敗時は前の画像を保持する。旧クライアント・設定書出しには元の形式を返す。一覧は全件読み取りを継続する。運用と制約はDecision0025参照。

### 通常投稿の画像枠を25枚へ変更（2026-11-20）

本人指定で、AWS全AI合計のローリング24時間枠を4枚から25枚へ一時的に拡張。失敗も試行数に含め、既存の試行履歴を保持する。`media.ROLLING_IMAGE_LIMIT = 25`で管理する。抽選10%、1投稿1〜4枚、月額予算、ブログ専用の日次3試行枠は変更しない。従来の4枚という記述はこの変更前の値。元へ戻す場合は定数を4へ戻してWorkerを配布し、履歴は削除しない。

## AWSプロフィールと@ID別領域（2026-11-20）

Decision0028に従い、単一所有者の接続内で複数の本人プロフィールを作成・選択できる。`USER_PROFILES`／`USER_HANDLES`と非公開S3画像を正本にし、GET/POST/PUT `/v1/profiles`（iPhoneは`/v1/app/profiles`）で扱う。改訂条件付き保存・@ID一意制約・不変UUIDを使う。最初の本人は従来領域を維持し、新プロフィールのWORKSPACE_*をUUIDのpartitionへ分離する。本文・会話・返信ジョブ・カーソルが分かれ、WorkerもプロフィールUUIDを引き継ぐ。

iPhoneはプロフィール別のApplication Support／Caches／UserDefaultsとSQLiteを使い、切替時にStoreを再作成する。内部／外部バックアップ・復元待ち領域も同じ保存先に対応させる。ホーム上部は選択中の@IDを表示する。Webの送信待ち・反応記録もUUID別。既存の認証と所有者境界は維持し、追加の本人確認なしで選択する。複数ログイン利用者や@アカウントの共有権限は未実装。AI設定・公開自動投稿・フォロー・予算は共通で、端末投稿全体の双方向同期は行わない。

## 週次重要ニュース（2026-11-21）

WeeklyNewsScheduleが日曜20時JSTに既存Workerへweekly-newsイベントを渡す。weekly_news.pyは公式4配信の新しいsnapshotから過去7日を絞り、取得済み候補のIDで3件を解決する。活用実験係の通常投稿として本文・原文URL・発表日を保存し、iPhone／Webは既存のクラウド投稿取得で読む。週単位JOBS・共通lease・日次試行上限・月額予算・フォロー／設定revision条件を適用。独立した履歴DBや7日分の全記事蓄積は増設しない。ニュースが3件そろわなければ見送り、週次投稿に画像は生成しない。


## ニュース画像のURL参照（2026-11-21）

ニュース担当と公式ニュース／公開配信／外部検索を参照する投稿は、画像生成設定にかかわらず`source_only`として保存する。画像生成API・画像予算の予約・画像本体のS3保存を行わない。ニュース担当は生成ヘッダー必須ブログの選出からも除外する。創作投稿の画像生成は従来の設定・抽選・予算で継続する。

`news_images.py`がRSS/Atomのthumbnail・画像enclosure・本文内imgを解析し、なければ既存の許可済み公式配信hostと人物に明示設定された検索domainの記事HTMLから`og:image`／Twitter画像を調べる。記事取得はHTTPS・転送禁止・600KB・3秒に制限し、失敗は本文保存を妨げない。画像本体は取得せず、`sources.imageURL`と出典URLをDynamoDBのsnapshotへ保持する。週次ニュースも同じ経路を使う。

iPhoneはクラウド参照と端末ニュースの出典snapshotを使い、記事画像を既存添付画像より優先する。端末ニュースは引用URLの検証後に共有用画像URLを解決する。画像表示はHTTPS・転送禁止・2MiB・8秒の一時メモリ読込で、SQLiteの写真添付へ変換しない。Webは元URLを直接参照し、外部HTTPS画像を許可するCSPとno-referrerで表示する。両画面とも記事画像がない／読込失敗の場合は本文だけにし、生成画像へ戻らない。URLの失効や配信元の外部表示制限による非表示は許容する。過去のS3画像・投稿は削除しない。

## 自動投稿のAPI前判定

通常Workerは共通lease取得後、有料検索・本文生成より前に`generation_preflight.py`で入力hashを照合する。`GENERATION_PREFLIGHT`は人物ごとのhash・期限・結果（90日TTL）を保存し、新着資料／記事／設定変更で待機を解除する。JOBSの事前見送りは生成API未使用を示し、AWSの実行・DB利用は残る。待機条件と対象外はADR0029を参照。

### WebのURLと履歴

`workspace-modes.js`で画面を`index.html#/`（ホーム）、`#/ai`（AI一覧）、`#/ai/人物ID`（プロフィール）、`#/profile`（本人）、`#/library`（参照資料）、`#/settings`と配下（設定・運用）へ対応させる。静的S3／CloudFrontと既存Cognito callbackを維持するためhash形式を採用する。画面表示は`app.js`、プロフィール・読み込み済み投稿の復元は`workspace.js`へ委譲し、履歴復帰時に一覧を置換取得しない。履歴にスクロール位置・読み込み件数・絞り込みと表示中投稿の基準位置を保持する。再読み込みで一覧が失われた場合は保存件数まで取得し、遅延描画の高さ変動を基準投稿で補正する。

## AIレター・AIブログのWeb閲覧（2026-11-22）

AIブログは既存の`ARTICLES`と`POST_MEDIA`を認証付きで参照する。Webの新規閲覧面だけReactを導入し、静的bundleを既存S3＋CloudFrontから配信する。既存画面・認証・投稿の状態管理は維持する。

AIレターの原本・生成・通知は端末SQLiteに残し、通常クラウド同期が本文・差出人・日時・届いた理由・公式ニュースURLを所有者共通の`AI_LETTER`／`AI_LETTERS`へ複製する。関心サマリー・元投稿本文とIDは送信しない。Webの既読と端末の既読を単調に統合し、Webからの本文編集・削除・独立生成は提供しない。詳細はDecision0031。

### Webの画面位置と同梱アイコン

設定・運用の5画面も、ホーム・AI一覧・参照資料と同じタブ別の最終位置を保持する。ブラウザ履歴ごとの位置保存とは分離する。操作用のLucide SVGとAWS構成図用の公式SVGをHTML内のsymbolへ同梱し、静的画面はuse参照、動的ボタンはicons.jsで補う。SVGは装飾扱いとし文字ラベル・aria-labelを維持する。AI本人のアイコン・名前には操作アイコンを追加しない。SVG表示のために外部配信元へアクセスせず、アイコン用の新規パッケージも不要。

## Web統計への統合（2026-11-22）

従来の投稿管理・実行履歴の独立ページを廃止し、費用・使用量を「統計」へ統合。投稿の本文一覧と実行結果一覧を件数へ置換。AI別投稿件数、画像・参照あり件数、実行結果別件数、操作別設定変更件数は取得済みデータから算出し、未取得分と集計範囲を表示する。旧URLは統計へ接続する。既存の投稿詳細処理は互換コードとして残るが、統計には詳細を開く導線を設けない。

## Learnleaf学習Web（ローカル実装・既定無効）

`web-learning/learning.jsx`を`admin/learning.js`へ静的bundle化し、既存の認証／navigationと接続する。既存ブログAPIやDOCUMENTSは流用しない。共通SecondBrain access tokenでLearnleafの`/v2/me`・catalog・記事download・stateへアクセスし、本人の旧領域解決はLearnleafサーバーだけで行う。署名本文へtokenを転送せず、許可origin・UTF-8・hashを確認する。学習記録はプロフィールと独立し、全backupとrevision CAS・Swift互換mergeを使用する。Webの記録はメモリ保持・明示保存。設定・制限は`CloudBackend/web-learning/README.md`を参照。本番接続は未確認。

## YouTube動画の発見（2026-11-22）

ペルソナの`externalSearchMode`は従来のWeb検索とYouTube公開RSS取得を分ける。`youtubeSettings`は確認済みchannelIds・maxAgeHours・minViews・includeTerms・excludeTerms。既存のsource_settings、改訂競合、backup経路を共用する。取得結果は動画ID・原題・発信者・公開時刻・確認時刻・再生数・URLを持ち、候補を最大1件返す。自動投稿は原題＋URL、Web会話は候補または未確認を返し、LLMで内容を補完しない。同一人物／動画IDのYOUTUBE_USEDは投稿transactionに含める。従来の有料検索・生成・画像・自動ブログ経路をこの担当では使用しない。取得範囲と人気指標の制約はDecision0032を参照。

### Web統計の全件取得（2026-11-22）

投稿・実行・設定変更は既存管理APIのcursorを最後まで取得してから確定する。途中のページを全体件数として表示せず、失敗やcursor循環時には直前の確定済みデータを保持する。IDを持つ投稿・実行はIDで重複排除し、IDを返さない設定変更は各記録を保持する。AI別投稿件数と概算費用表はdetails内に初期折りたたみ。投稿合計はAI別選択の影響を受けない。実行履歴の対象は保持期間90日内の現存記録。API・DBの仕様変更はない。

## Web一覧とフォームのReact表示境界（2026-11-22）

`web-reading/views.jsx`のPersonas／Documents／Post／People／Summary／table等をcontrollerから表示modelとcallbackで更新する。投稿行は由来＋IDでkeyを固定し、追加取得でDOMと本文展開を保持。画像・フォローの副作用はNativeRegionで既存controllerへ委譲する。動的rootは置換前にclear、認証終了時にresetし、取り除かれた集計カードのrootも破棄する。

`generate-form-contract.cjs`が配布対象HTMLの静的タグ・属性・初期値をビルド時に抽出し、`build-views.cjs`が仮想moduleとしてviews.jsへ含める。起動時に主要画面とフォームをReactで初期化し、その静的rootは再描画しない。非制御入力とdisabled・選択肢・未保存下書き・保存改訂は既存controllerが所有する。画面の値をReact stateへ全面移植したものではない。既存の許可host検証・安全な文字列表示・認証世代・非同期結果破棄を保つ。

## ミオの管理補助と動画共有取得

ミオだけに`mio_agent`の読取ツールを提供する。既存の所有者認証とプロフィール境界を維持し、登録AI・生成状態・共有のAI投稿・選択プロフィールの共有投稿・明示許可資料の題名と抜粋を取得する。Web会話のResponses APIへ関数結果を返すが、削除・設定変更・外部送信・認証情報取得の関数はない。通常投稿では取得済みの管理状態をpromptへ追加し、重み付きの巡回で選出する。

既存の公開情報15分Schedulerはホロライブ公式名簿の12チャンネルを共有取得し、`YOUTUBE_FEEDS`に24時間以内の検証済み候補を保存する。担当人物は全対象キャッシュから条件一致を選ぶ。歌ってみたは公開検索→動画ページの本人チャンネル照合→実RSSで日時・再生数確認の順で選別する。外部情報をモデルの推測だけで投稿へ変換しない。

### 投稿頻度とミオの運用確認

指定8人の通常自動投稿はJSTで各1成功/日。DynamoDBの`PERSONA_DAILY`と投稿を同時に条件付き確定する。既存5分Workerから10分枠で`persona_monitoring.py`を実行し、公式配信の更新・日次状況・取得失敗・緊急候補を`SYSTEM/MIO_MONITOR`に集約する。監視自体は生成停止中・夜間も継続し、OpenAIを使わない。所有者admin APIとWebのミオ専用ツールが同じ状態を参照し、確認の再依頼は既存Workerへ非同期送信する。緊急候補だけ通常巡回・日次枠・人物休止・夜間を迂回するが、全体停止・日次200試行・月額予算は越えない。公式配信未接続の担当や即時性の限界はDecision 0034を参照。

同日追加: `official_watch.py`が民藝館・美術館・消費者庁の公式告知を既存共有取得へ接続する。HTMLの発表日は日単位なので、初回を基準に以降の新規／更新の観測時刻を別に持つ。既存の見出しを再取得しただけでは新着化しない。リコールは商品分野別に1担当へ割り当てる。iPhoneも`/v1/app/mio/management`と`/v1/app/mio/check`の所有者app認証ルートを使い、ミオ宛返信／生成準備で最新状態を取得する。`MioManagement`の指示はミオにだけ付与し、未取得時に人数・実行結果を補わない。再確認は既存Workerへの非同期依頼であり、投稿・設定変更・削除の権限は追加しない。


## 毎時の天気bot

`weather_bot.py`が既存5分Workerの通常起動で時間別JOBSを予約し、夜間を含め毎時1試行する。bot役割は通常投稿・ブログ巡回の対象外。全体停止・日次試行上限・フォロー・設定改訂・予算とleaseは既存の境界を共用する。気象庁の東京地方予報と東京観測JSONだけを取得し、時刻・品質・欠測を検査。天気／数値／対象時間はコードで本文を構成し、OpenAIには服装の目安だけを生成させる。品川区の独自観測・独自予報は作らず、体感温度の参考計算を発表値と区別する。

### 分野別指示・担当判断・ミオの分析報告

`persona_roles.json`と承認対象IDを基に、役割と分野を設定する。DynamoDBの`DOMAIN_STANDING#分野`は常設指示、`DOMAIN_TASKS#分野`は個別指示、`DOMAIN_ACTIVE#分野`は有効な指示の一覧、`DOMAIN_AUDIT#指示ID`は改訂履歴、`DOMAIN_RESULTS#指示ID`は担当判断と公開結果。`DOMAIN_TOPIC_OWNER`と`DOMAIN_PUBLICATION`／`DOMAIN_PUBLISHED_URL`で速報の担当予約と既紹介の根拠を共有する。

Workerは状態確認と天気botを実行したうえで、ミオの毎時／変更報告、担当指示、通常の担当巡回へ進む。個別指示の処理は改訂・lease・フォロー・全体設定・期限・日次枠を照合して公開結果と同時に確定する。通常巡回も常設指示を読み、実際の題材と結果を返す。ミオは`DOMAIN_REPORT_PENDING`の変更と全分野の状態を分析し、報告をTimelineへ保存する。本人が有料AI分析を了承したため、毎時報告はmediumの分析と最大2件の指示記録を利用する。変化のない確認では有料AIを呼ばない。

iPhoneのミオ会話は既存の直接Responses APIに限定関数を追加し、所有者app認証の管理APIで実行する。モデルへ渡す関数は登録済みの状態確認と指示台帳操作だけ。プロフィール／接続の切替、依頼IDの再送、取消と完了の競合を区別する。既存の一般設定・秘密情報・削除権限は拡張しない。

## 公開APIの専属解説返信

固定4ペアの元投稿を確定する際、日別`KNOWLEDGE_REPLY_PENDING#日付`へ10〜25分後の候補も記録する。既存5分Workerの管理／指示処理後に最大1件を処理する。解説担当は通常巡回から除外する。追加Web調査とmediumの本文生成を既存の月額予算経路へ通し、公開API資料と元投稿を検討対象にする。

元投稿単位の`KNOWLEDGE_REPLY_USED`と担当日別の`KNOWLEDGE_REPLY_DAILY`、返信POST、生成履歴、全体成功数を同時確定する。`SYSTEM/KNOWLEDGE_REPLY_SETTINGS`が全体有効状態と改訂を持つ。元投稿の存在・本文と両担当の有効／フォロー・設定改訂・排他所有者を保存前に検査する。新しいScheduler・Lambda・IAM権限は追加しない。

返信POSTのparentIdをiPhoneの既存repliesToへ取り込み、Webは元投稿抜粋を表示する。DB schemaは増やさない。詳細はDecision 0036。

## 無料公開資料APIの専属アカウント

`open_data.py`の固定9取得先（シカゴ／クリーブランド美術館、arXiv、Europe PMC、NASA画像、米国議会図書館、世界銀行、GBIF、Nobel Prize）を既存の6時間共有取得へ接続する。e-StatはappID未登録のため人物・取得先とも休止。10人は各担当の資料だけを参照し、各JST日1成功、全体試行枠・予算・lease・フォローを共用する。既紹介URLは既存DISCOVERY_USEDで原子的に再紹介を防ぐ。取得失敗・根拠なしなら本文生成前に見送る。

解説を最大1,800文字、参照情報込みで1,900文字まで生成へ渡す。古い作品・観測・統計は確認日を正規化用publishedAtに使い、dateLabelと本文内の制作年代・観測年・統計年を保持して新着と誤認させない。新規画像は美術館2館とNASAで画像URL・元資料URL・credit・利用条件を分け、既存の画像と本文の対応判定を経て採用する。画像本体のS3複製や画像生成はしない。利用条件を確認できない画像は付けない。GBIFは観察者名や細かな座標を生成へ渡さない。共有cacheは50件単位のページングで全件取得する。

## 専属解説AIの引用投稿（2026-11-24）

専属解説4ペアの新規投稿は`knowledge_commentary.py`から`quotedPostId`と`quotedPost`付きの独立投稿として保存する。引用元の全文・投稿者・日時・モデル・出典のsnapshotは投稿と同時確定し、Webでは本文の下のカードと既存投稿詳細で読む。過去のparentId付き返信と既存KNOWLEDGE_REPLYの待ち行列・成功markerは保持する。iPhoneは新規引用投稿を単独投稿として同期し、引用元カードはWebだけに実装。Decision 0037を参照。

### 通常担当の順番と優先処理（2026-11-24）

通常担当の選択はSYSTEM/NORMAL_ROTATIONの最後のIDを基準にする。カーソルのCAS更新を通常JOBS・日次試行・共通leaseの予約transactionに含め、予約競合では進めない。報告・引用・緊急処理が枠を使っても通常の順番を保持し、日次成功済み・人物休止は有料生成せず次へ進める。起動周期は既存5分のまま。同じ緊急候補hashは最大2試行（初回と30分後の再試行）に制限する。Decision 0038を参照。

通常の公開資料取得は、明示した一時エラーに限り鮮度内の既存cacheを利用できる。state=cachedと最後の取得失敗を分離し、緊急候補の判定には使わない。NDLは公式OpenSearchのRSS書誌、LoCは公式公開の小容量Sanborn地図標本を取得する。公開サンプルを所蔵全体や新着とは扱わない。

### 記事の画像OFFと通常資料の補足（2026-11-24）

緊急候補では定時降灰予報を新規重大事象として扱わない。日中の既存候補の再試行は前回試行後に通常カーソルが進んでいなければ保留し、通常担当が進む余地を設ける。新規重大情報の初回処理と夜間の緊急再試行は維持する。

画像生成OFFの人物の記事は、任意のheaderImageを持たない本文のみのARTICLESとして日次公開済みと原子的に保存する。POST_MEDIA・画像予算・画像APIは使わない。画像ON時の障害と当日記事最大3試行は従来どおり。

通常共有資料の候補は公開鮮度等の検査後、最大32候補から担当境界・紹介済みを照合して2件選ぶ。短い見出しだけなら、検索ONの通常Web担当だけ、公開テーマ・公開見出しと許可ドメインで最大1回の補足検索を行う。SOURCE_EVIDENCEに6時間共有・7日TTLの結果を保存し、cache利用では新たなusageを計上しない。調査の起点も参照へ残す。緊急候補・YouTube・専用資料APIへは適用せず、全体3参照と予算を維持する。Decision 0039を参照。
