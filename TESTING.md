## iPhoneの設定・検索導線（2026-11-22）

下部タブはホーム／AIレター／AIブログ／プロフィール／設定の順。従来の「AI機能」導線は「設定」へ読み替える。プロフィールの歯車と設定の完了ボタンは廃止。外観・通知・共有・バックアップ・エラーログと既存AI機能を設定から確認する。

ホームの検索欄・投稿者／返信フィルター・振り返りボタンがなく、右上の虫眼鏡から「投稿を検索」ページを開くことを確認。本文検索、投稿者と返信表示の組み合わせ、追加読込、空結果、詳細への遷移、ホームへ戻った時の通常一覧を確認する。タグ・ブックマークも検索ページのフィルターメニューから開く。「設定 → 旧機能 → 振り返り」からサマリー・週間レビュー・日記・分析が引き続き利用できることを確認する。

`ThoughtFlowUITests.testSettingsAndSearchEntriesAreConsolidated`に入口の回帰確認を追加。今回のXCUITest実行・実機操作は未実施。

# Testing

## Web取得失敗・認証更新・複数タブ

`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin_api_retry.cjs CloudBackend/tests/test_admin_startup.cjs CloudBackend/tests/test_admin_workspace.cjs CloudBackend/tests/test_admin_operation_integration.cjs`で、認証待機後の一斉通信防止、待機中429の延長、複数タブ共通の開始間隔、保存拒否時の代替、旧session取消、書込再送禁止、管理取得失敗時のホーム独立表示、初期取得の重複抑止、失敗の0件上書き防止、再試行順序を検証する。

配布候補は`SECONDBRAIN_API_APP`と`SECONDBRAIN_STARTUP_APP`へ候補app.jsの絶対パスを指定して対応するテストを実行できる。`SECONDBRAIN_WORKSPACE_SCRIPT`は候補workspace.jsの指定。ローカルの未配布UI変更に依存する既存テストと、今回の取得回帰を区別する。

本番では専用タブでログイン後の新規取得→ホーム→AI画像→各読書画面→資料→統計を確認し、別タブ同時取得とページ再読み込みも実施。最終的な表示だけでなく、取得失敗中の表示とconsoleのリソース別HTTP状態を確認する。学習は一覧と署名発行／S3本文取得を別に検証し、一覧成功だけで完了にしない。

用語・旧名と内部名称の対応は[`TERMINOLOGY.md`](TERMINOLOGY.md)を参照。型名・パス・保存形式は既存の名前を維持する。

課題と実機確認待ちの管理先は[`QUALITY_BACKLOG.md`](QUALITY_BACKLOG.md)冒頭の一括確認キュー。ここは検証方法を記載し、実施状態は課題IDごとに課題表へ記録する。実機確認は本人の指示で後日まとめて実施する。

## 地域ニュース

`python -m unittest discover -s CloudBackend/tests -p 'test_regional_feeds.py' -v`で地域・火山タイトル抽出が最新8件の切出前に行われること、Atom authorの地域照合、別地域の除外、2人の配信範囲分離、60→62の原子的登録・再実行時フォロー保持、同一URL/validatorのHTTP共有を確認する。気象庁の随時情報が0件でも警報なしと断定しない。実取得・本番キャッシュの確認は隔離テストと分けて記録する。

## 公開情報の共有取得・追加人物

`python -m unittest discover -s CloudBackend/tests -p 'test_public_feeds.py' -v`でRSS2/Atom/RDF/公式JSON、発表日時の不明/未来/古い情報、DTD・不正host・認証情報付きURL・不正port拒否、8件/文字数上限、同じ間隔の非再取得、304と失敗時保持、期限切れ/失敗のAI非参照、関連なし/担当範囲/最大2参照、取得専用Workerの生成なし、安定UUID・有料検索/画像OFF、10人追加の原子的件数更新・再実行の冪等性を確認する。

`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin_public_feeds.cjs`で失敗・期限切れ表示、危険URLと別hostの除外、見出しをHTMLとして実行しないことを確認する。管理画面の登録先展開・更新・有効停止はログイン後の実画面確認と区別する。

2026-11-20: バックエンド全102件成功後、登録transactionの冪等性テストを追加し対象9件成功。JS全13件成功、IaC lint成功。本番24配信先すべて取得成功・177見出し、追加人物10人すべて最大2参照・抜粋合計1000文字以内を実キャッシュで確認。Lambda配布SHA一致、定期取得15分、有効、人物数45人を照合。iOS変更・Simulator使用なし。テスト端末作成/削除0、XCTestDevices残容量12KB。ログイン後の管理画面・追加人物の実機同期・自然発生の投稿品質は未確認。


## AI設定の分離・フォロー（2026-11-20）

AI一覧では各行のフォロー状態と操作を確認する。解除／再フォローで一覧内に留まること、名前からプロフィールを開いた表示との一致、取得中・未確認・ログアウト時の更新禁止、失敗時の再取得、長い名前・大きい文字・VoiceOverを確認する。検証用に解除した人物は終了時に元のフォロー状態へ戻す。

以下は従来のiPhoneペルソナ編集・JSON取込・端末自動投稿のUI確認手順を置き換える。AI人物画面に設定編集・追加・JSON取込がなく、サーバー設定と資料が閲覧専用であることを確認する。通常の投稿・返信・保存と人間プロフィール編集は維持する。

バックエンドの`test_follow_is_idempotent_and_unfollow_stops_all_automatic_generation`と`test_missing_follow_defaults_to_paused_and_unfollow_during_generation_cancels_save`は、解除後の投稿／ブログ／画像API未呼出し、状態再読込、再フォロー、権限・型検証、設定不変、生成途中の解除による保存拒否を確認する。

実環境では新API・Worker・iPhoneを反映した後、フォロー／解除の再起動後の保持、未フォローの休止、再フォロー後の通常枠での再開、管理画面の人数表示、AWS設定変更が端末へ取得されて端末から書き戻されないことを確認する。2026-11-20に本番AWSとVesperaで、フォロー・通常再起動後の保持・自然な定期生成1件・解除・実Workerの対象0件と生成件数不変を確認済み。GatewayのJWT／scope専用GET・PUTルートもIaCテストに含める。詳細は`sessions/2026-11-20-server-ai-settings-and-follow-production.md`。


## Test Strategy

UI非依存のドメイン／永続化／ExportはSwift PackageとしてLinux/macOS共通で検証します。SwiftUI appとXCUITestはmacOS/XcodeのSimulatorで検証します。

## このMacの端末指定

Simulatorは既存のiPhone 17e（iOS 26.5、UDID `EB3A49ED-6553-4D7E-B933-387951643EAB`）だけを再利用します。実行前に`xcrun simctl list devices available`でUDID・端末名・OSを確認し、見つからない場合や互換性に問題がある場合は理由と必要な対応を報告します。代替端末の作成・選択やOSランタイムの追加・更新は自動で行いません。起動時の`simctl`にもこのUDIDを明示します。

既存アプリ・テストデータの初期化・削除にはユーザーの明示的な依頼が必要です。テスト前後の`XCTestDevices`一覧・容量記録、安全な後片付け、作成・削除数の報告は`AGENTS.md`のストレージ管理規定に従います。実機確認には接続済みのiPhone 12 mini・iPhone 13・iPhone 17eを利用します。

## Unit / Persistence Test

`PersonaConversationPilotTests.swift`は人物別の本人との会話取得、別人物・AI同士・削除済み・未来・現在の会話の除外、関連照合と日時・根拠ID付きpromptを検証する。`CloudBackend/tests/test_persona_history.py`と`test_backend.py`では、人物別履歴の取得上限、初回探索、入力量、正規化／類似文の抑止、ニュース更新の許容、履歴と投稿のtransaction、見送り時の非保存を検証する。自然さの評価は実会話を用いた継続確認として、機械テストの成功と分けて記録する。

ペルソナ設定は、生成設定の書き込み失敗時に名前と@IDの変更も取り消すことをCore testで確認します。専用UIテストは、入力不足の保存エラーがポップアップに出ることと、旧GitHubパスのないペルソナでiCloud資料の設定を保存し、編集画面を開き直して確認できることを検証します。

ニュース自動投稿は、保存済み投稿のみの日次20件上限、日付変更時の上限リセット、即時リトライ3回と10分間隔のリトライ10回後の停止・再開、出典付き投稿の保存、出典なし／見送り／重複時の非保存、ペルソナ設定の保持をCore testで確認します。専用XCUITestは分離したテスト設定とモックの引用URLを使用して、「AI機能 → AI設定」の全体スイッチでの有効化・復帰・投稿と、投稿詳細にWeb出典ボタンやURLが表示されないことを確認します。実通信の試験はOpenAIキーと関心分野を設定した個人所有端末で行います。 画像生成の保存先は、モックのニュース投稿が指定IDで保存され、そのIDでJPEGを追加・再取得できることをCoreテストで確認する。実機では設定のオン・オフ、本文が先に表示されること、画像到着後のラベル・拡大表示、失敗も含め24時間に4回までで、5回目は画像生成を呼ばないことを確認する。

ニュース自動投稿の話題選択は、両モードの生成指示、履歴なしの初回、最新20件・各500文字の上限、ペルソナJSONの往復と旧形式の読み込みを `PersonaTests` で確認します。画面操作で確認する場合は、別々のペルソナに異なる話題の選び方を保存し、各編集画面を開き直して確認します。

AI同士の会話は `ThoughtTimelineTests.swift` で、開始と終了の抽選、最初の2人だけによる交互返信、10往復の強制終了、直近24時間で5件の上限と時計が戻った場合を確認します。画面ではAI単独投稿の「この投稿への返信・続き」から返信をたどれます。

バックグラウンド投稿は実機で確認します。「Appのバックグラウンド更新」を有効にし、関心分野を設定したペルソナとOpenAIキーを用意します。OpenAI設定の「バックグラウンドで投稿」をオンにしてホーム画面へ移動し、初回ロック解除済みの端末をロックします。iOSが実行した後に、投稿の表示、日次上限、処理中の復帰による同時実行の有無を確認します。設定をオフにすると、次の実行機会にバックグラウンド検索が行われず、起動・復帰時の検索は引き続き行われることを確認します。

```bash
swift test
```

入力境界、SQLite、Persona、AI Reply／Context、タグ、ローカル分析、backup、Export、Historyに加え、Timelineの初回30件・30件単位追加読込・同一日時UUID cursor、Actor handleの正規化・一意性・ID維持、Human／AI Mention snapshotと範囲、Conversation Treeの両Relation統合・branch・currentPath・最新leaf、同一対象への複数AI各1返信、日次サマリー v3のHuman限定取得、Humanタグ限定、AIタグ候補のHuman index解決／不正index除外／生成時非保存／明示追加、Relation、共通時間帯とtimezone境界、空Insight、旧Summary decode、SQLite再読込、stale previewを検証します。

週間振り返りは月曜〜日曜の完了週境界、本人の投稿限定、Terraの`weeklySummary`／medium／8,192 token、同週Summary置換、次週Plan候補の生成時非保存／明示確定、schema v20のSQLite round-tripを`WeeklyReviewTests.swift`で検証します。

Apps / Tools Hubは`SecondBrainAppTests.swift`で空名、負の表示順、不正URL、WebのHTTP、非local host、危険scheme、kind／launch target不整合を拒否し、Local WebのHTTP、External Deep Linkを許可するDomain境界を検証します。SQLiteはschema v22のCRUD、固定UUID、表示順、お気に入り、Default Catalog v2の初回seed／再実行時の非重複、v1適用済みDBへのStudy Appだけの追加、ユーザー編集の保持、削除後の非再生成、URL末尾slash／query／fragmentのround-trip、既存投稿を保持するv20→v22／v21→v22 migration、catalog version履歴を検証します。Preview fixtureはDefault CatalogとIDが重ならないことも確認します。2026-11-20のMacでの全Core244件成功に、この領域のテストを含む。過去のWindows環境での未実行記録とは区別する。

Persona 参照資料／参照資料 Routing v1はAGENT.md解析、`{current_project}`展開、unsafe path拒否、Markdown front matter／heading chunk／draft除外、SHA差分同期・削除・offline cache、日本語自然文queryのtrigram検索、長いchunkの一致箇所周辺2,000文字excerpt、FTS route／metadata優先、最大件数、0件、AI Reply／Persona Post promptの参考資料境界とUsage metadataを`ExternalBrainTests.swift`で検証します。

ナレッジ下書き Pipelineは5種のtype、6種のsource、front matter、safe slugと`drafts/`path境界、同日同名Draftの一意path、SQLite再読込後のpath維持とDraft単位削除、source外の事実を追加しないprompt、Human／AI区別、journal固有フォーマットと過去の記憶として扱う取得時ルール、ローカルFTS最大3件、0件、AI生成、`status: draft`のRetrieval除外を`ExternalBrainTests.swift`で検証します。GitHub Contents write／deleteのtoken未設定、権限、offline、同名conflict、new-file-only、保存・削除失敗時Draft保持はMac上のURLProtocol／実Repository検証対象です。

ナレッジ Review & Promoteは許可された状態遷移、unreviewedからの直接Promote拒否、schema v12 Draft／ナレッジ round-trip、Draft FTS、Promote metadata、Draft除外とpromoted ナレッジの即時FTS反映を`ExternalBrainTests.swift`で検証します。Review lifecycle eventはAI Usageと分離しtoken情報を持ちません。

ナレッジ Quality & Consolidationはschema v14で追加され、現在のschema v27でも完全一致duplicate、無関係ナレッジの候補除外、stale条件、candidate dismiss、ナレッジ本文不変、Archive／Supersede metadata、retrievalCount／lastRetrievedAtを`ExternalBrainTests.swift`で検証します。Quality解析とローカルMerge DraftはAI clientを受け取らないpure/local境界です。

GitHub Repository Settingsは設定modelのCodable round-trip、secret fieldを持たないこと、Draft／ナレッジ pathのdomain正本、401／403／404とrate limitの分類、AIプロフィールの接続状態で実接続成功時だけverifiedになることを`ExternalBrainTests.swift`で検証します。UserDefaults復元、Keychain保存・置換・削除、既存GitHub clientへの同一設定反映、GETだけの実接続確認、プロフィール上の緑ライトと最終確認日時はMac上のapp integration検証対象です。

AI API Usage Analyticsは`AIAPIUsageTests.swift`で現在のschema v27における保存・再読込、ナレッジ下書き source type、success／failure／cancel／retry、Persona有無、参照資料有無、character、実測tokenのnil保持、Latency、Error分類、今日／7日／30日／全期間と各dimension、本文系columnを持たないprivacy、Telemetry書込失敗時の生成結果維持を検証します。v13なのに追加列が欠けた既存DBを構築し、起動時の非破壊補修、該当SELECT、再実行可能性も検証します。加えて、最新versionを名乗りながら旧Relation制約を持つDBのv15自動補修と、必須table欠落をhealth checkが拒否することを検証します。生成requestについてはPersona系の`concisePersona`／low／8,192 token、日次サマリーのOpenAI／`dailySummary`／medium、ナレッジ下書きの`knowledgeDraft`／mediumが固定されることをCore testで確認します。

AIペルソナの投稿・返信は、4,000文字でのSQLite保存・再読込と4,001文字の拒否を `ThoughtTimelineTests.swift` で確認します。人間の投稿は140文字での保存と141文字の拒否を確認します。

投稿添付写真は、v24からの移行、SQLite再オープン、バックアップスナップショット、論理削除後の非表示、メンション保存失敗時の一括ロールバックをCoreテストで確認する。画面では、新規投稿で写真を選択・変更・取り外しできること、画像読み込みに失敗しても本文と直前の写真が残ること、投稿後にホームと会話詳細で写真が表示されること、詳細の写真をタップして拡大できることを確認する。

## UI Test

ホームの先頭で下に引っ張り、更新が完了すると一覧へ戻ることを確認します。通常の一覧と空の一覧で操作し、検索中はキーワードが保たれること、有効なAIペルソナがいる場合はひとことが一時表示され、投稿として残らないことを確認します。

`testTimelineBodyDoesNotEnterTextSelectionOnTap` は、ホームの本文タップで選択UIやキーボードが出ずホームに留まることを確認します。全文コピーは`testThoughtBodyCopyActionIsAvailableFromTimelineMenu`で投稿メニューの「本文をコピー」から確認します。

長いAI投稿はホームとメンションの一覧で先頭200文字を表示します。200文字以下では「続きを読む」が表示されず、201文字以上では同ボタンから全文をスクロールできることと、閉じると元の行に戻れることをSimulatorで確認します。 `testLongAIReplyOpensFullBodyWithoutExpandingTimelineRow` はテスト用の自動返信を使って、ホームの200文字プレビュー、シートの4,000文字の本文、閉じたあとの行の位置とサイズを検証します。

`AiTextAppUITests`はホーム／AI機能／AIレター／AIブログ／プロフィールの5タブ、Home右上から開く振り返り、Home上部の本文検索とDetail遷移、Home Composerの投稿、メンションメニュのAIペルソナ選択による`@handle`本文挿入、投稿本文コピー操作、プロフィールから開くメンション・返信履歴のセグメント切り替えとホーム共通行表示、AI機能のペルソナ／使用状況／GitHubの参照資料入口、AIサービスの接続からGemini／OpenAI／Claude各詳細への入口、接続一覧を経由するOpenAIキー設定とツールの入口の非表示、`@mio`の自動返信、投稿詳細での直属の返信の表示、開いている投稿への返信、Homeで返信2件目以降が初期非表示となることと全件表示への切替、振り返りのサマリー閲覧専用ページ・日次サマリー生成・Analytics入口、共通Profile表示、Profile右上から一般Settingsへの導線を検証します。投稿に紐づくタグ、Continuation、日次サマリーなどの主要flowも維持します。

Theme UI testは4テーマを順に選択し、ホーム／AI機能／プロフィールとタブバーの各組み合わせをScreenshot attachmentへ保存します。最後に再起動して選択状態が維持されることを確認します。投稿一覧と返信は共通`ThoughtRow`のフラットな行として表示し、投稿ごとのSurface・Glow・影・ぼかしを使わないことをコードレビュー対象とします。

ローカル分析UIは「Timelineで1件投稿 → 分析を開く → 今日／7日／30日／活動日／活動日平均 → 日別カレンダーの今日が1件」をXCUITestで確認します。日別カレンダーの配置・濃淡・今日の枠線、locale曜日、時間帯、タグEmpty State、Continuation説明はSimulatorで目視とVoiceOver確認も行います。

```bash
xcodebuild -project AiTextApp.xcodeproj -scheme AiTextApp \
  -destination 'platform=iOS Simulator,id=EB3A49ED-6553-4D7E-B933-387951643EAB' \
  -parallel-testing-enabled NO -maximum-parallel-testing-workers 1 \
  -maximum-concurrent-test-simulator-destinations 1 test
```

キーボード表示、140文字、複数件、Dynamic Type、Light/Dark mode、VoiceOver label、Share Sheet保存先に加え、メンション付き投稿のAI返信プレビュー／送信／生成中disable／Detail返信表示、AI要約の送信確認／loading／失敗／再試行／Mock表示／再要約、Files／iCloud Drive picker、Restore後の再起動をSimulator／実機で手動確認します。

ナレッジ下書きはAI Reply／Persona Post／日次サマリーの各導線、type選択、生成前非通信、編集可能Preview、保存予定path、関連資料、GitHub保存の明示操作、失敗後の内容保持と再試行、保存後の手動sync、Usage Dashboardの`Knowledge Draft`表示を確認します。

AIペルソナの一括管理は `PersonaTests` でJSONの往復、UUIDを維持した更新と再取り込み、既存投稿の参照、設定・無効状態の復元、@ID衝突時の全件ロールバック、JSON内の重複と未対応バージョンの拒否を確認します。Simulatorでは「AI機能 > AIペルソナ」から「JSONに書き出す」でファイルへ保存し、同じJSONを選んで確認をキャンセルできること、再度選択して取り込めること、編集結果が一覧に反映されることを確認します。

キャラクターの詳細は `PersonaTests` でSQLiteとJSONの往復、旧JSONでの詳細保持、空配列による詳細削除と、投稿・返信・ニュース検索のリクエスト本文への反映を確認します。

## Build

```bash
xcodebuild -project AiTextApp.xcodeproj -scheme AiTextApp \
  -destination 'platform=iOS Simulator,id=EB3A49ED-6553-4D7E-B933-387951643EAB' build
```

ビルドだけで確認できる変更ではテストを実行しません。テスト時は上記の並列無効・worker 1・同時destination 1を維持し、端末の複製を避けます。

本文検索は同一日時のカーソルでページ境界を確認し、合成データ2万件の全一致取得と先頭50件取得を計測する。ホームの表示条件は最大Dynamic Typeでの高さとアクセシビリティ監査をXCUITestで確認する。VoiceOverの実読み上げ順は端末で確認する。

## Firebase Integration / Device

日次サマリーは投稿がある日／ない日、要約済み状態、過去月移動、送信前payload、構造化各Section、再起動後の復元を確認します。要約済みの日は再生成ボタンから同じPreviewへ進み、失敗時は旧Summaryを保持し、成功時だけ同日の1件を置き換えることを確認します。実通信ではJSON応答が保存され、タグ／投稿／Continuationが変更されないことを確認します。

日記は日次サマリーの日別画面で、要約の有無にかかわらず本人の投稿がある日に「日記を作る」が有効になり、選択日付のjournal Draftプレビューが開くことを確認します。閲覧は振り返りの独立した日記カレンダーを開き、日記のある日だけ識別表示されること、GitHub同期済みの同日journal本文・状態・pathだけが日別詳細に表示されること、カレンダーから同期できることを確認します。日次サマリー／日記カレンダーの月・曜日・日付が日本語であること、日記Markdownの見出し・箇条書き・引用・強調が本文を変更せず読みやすく描画されることをSimulatorで目視確認します。

Promote元の`status: draft`と、日付・title・本文が一致する`status: active`が同期cacheに共存する場合、日記閲覧にはactiveだけを返すことをUnit Testで確認します。内容が異なる未登録の下書きは除外しません。

XcodeでFirebase package resolveとapp targetのcompileを行った後、Debug Providerを登録したSimulator、App Attestを登録した実機の順で明示送信を確認します。成功時のSQLite provider／model、未設定plist、未登録Debug token、App Check拒否、offline、429／quota、その他API、空応答を確認します。Console設定や実APIを必要とする検証は通常のUnit Testへ組み込みません。

OpenAI直接接続は個人所有実機だけで確認します。設定画面でAPI keyの未設定／保存済み／削除状態、Keychain保存後の再起動、401／403、429、offline、空応答を確認します。Persona Post／手動Reply／自動ReplyはOpenAIとlow、日次サマリーとナレッジ下書きはOpenAIとmediumが実応答・Usageへ反映されることを確認します。旧Gemini設定のペルソナやJSONを読み込んだ場合も、生成元はOpenAIと表示されます。API keyそのものをテストfixture、Screenshot attachment、ログへ含めません。TestFlight／App Store用archiveの検証前には、直接接続をバックエンド方式へ置き換えることを確認します。

## General Checks

Windowsで実装済み・Mac未検証の蓄積と一括実施順は`MAC_VALIDATION.md`を参照します。

2026-09-14には `ThoughtCore/ExternalBrain.swift` の型推論エラーで停止した。2026-11-19の作業ツリーではCoreテスト176件が成功し、同エラーは再現しなかった。

Apps / Tools Hub追加分の検証状態は、**Windowsで実装済み／Mac/Xcode compile未確認／Swift Testing未実施／Simulator未確認／実機未確認**です。Macでは既知compile blocker解消後、全Package test、schema v20→v22／v21→v22 migration、Default Catalogのseed／編集／削除／Backup・Restore、既存機能回帰を一度だけ実行します。

```bash
git diff --check
git status --short
git ls-files
```

## 未作成の振り返り

前日／直近の月曜〜日曜に本人の投稿があり未作成の場合、起動後もホームで操作でき、「振り返り」を開くと対象期間が表示されることを確認する。作成済み・本人の投稿なし・AI投稿だけの場合は案内しない。期間をスキップすると一覧から消え、通常の振り返り画面からは作成できる。判定ではAIを呼ばず、生成は対象画面の送信確認から実行する。

## 日記・振り返りの簡単保存

`ReflectionSaveTests`でUUID付きpathの衝突回避、path維持、front matterだけのstatus変更、新規保存、既知SHA更新、外部編集／削除時の拒否、同一内容再送、旧provenance JSON decodeと送信待ち／保存済みSQLite再読込を検証する。

専用`--ui-testing-reflection-save`は独立した一時SQLite・未設定のGitHub保存先とMockを使用する。`testJournalSaveFailureKeepsEditedContentInCalendar`は日記編集・保存失敗・送信待ち・一覧から再編集した本文保持を、`testDailySummaryGenerationOpensSaveEditor`は生成後の編集画面自動表示を確認する。実GitHubへは接続しない。

実機では日記／Daily／Weeklyの作成・編集・保存、GitHub同じpath更新、通信失敗後の再送、GitHub側編集時の衝突表示、再起動後の本文・送信状態を確認する。実GitHubとの通信検証は通常テストへ組み込まない。

生成中は画面内ProgressViewとボタンの生成中表示、保存中は端末保存／GitHub反映／更新の表示を確認する。処理中は保存・生成の再実行、入力変更・画面終了が無効となり、成功／失敗後に操作が復帰することを確認する。

## エラー・完了・重複通知

OperationErrorLogTestsで再読込・最新200件保持・診断情報だけのJSON schema・破損ログ保全・次の対応の分類を検証する。JournalDuplicateDetectionTestsは同日同本文を検出し、別日・別本文・同path重複を候補から除外する。

UI testJournalSaveFailureKeepsEditedContentInCalendarはエラーポップアップ・次の対応・ログIDを確認する。testReflectionSaveShowsProgressAndCompletionは、2秒待機の専用ReflectionWriting stub（実通信なし）で反映中・操作無効・保存完了／更新完了を確認する。testJournalCreationWarnsAboutExistingDayは同日の日記追加前確認とキャンセルを検証する。

## じぶんRAG

`swift test`で、新しい返信に実際に渡した抜粋がSQLite再オープン後も残ることと、既存データのv23移行を確認します。iCloud Driveの手動確認では、ファイルで小さなMarkdownフォルダを選び、再起動後に同じフォルダを更新できること、変更・削除が検索に反映されることを確認します。外部AIを使う確認は、テスト用の資料で返信を生成し、参照資料から抜粋と原文を開けることを確認します。


## 本人の記憶とLearnleaf資料

Coreでは、確認済み・参照有効・共有先が合う記憶だけの取得、旧メモリ下書きと参照資料の除外、SQLite再オープン、訂正・参照停止・削除、投稿・返信の参照スナップショットの保持を検証する。資料に含まれる人物情報が確認済み記憶に入らず、人物設定と別のpromptセクションになることを確認する。

UIでは隔離SQLiteのfixtureを使い、自分の投稿から「記憶に残す」を開くこと、記憶の保存・再編集・参照停止を確認する。実際のiCloud DriveではLearnleaf Documents / 学習を選び、読み込み済みファイル・検索結果・原文が意図した記事であることを確認する。


## スクロール負荷と定義済みスキル

写真付き120件の隔離SQLiteデータで高速スワイプし、初回30件より古い投稿へ追加取得できることを確認する。XCTOSSignpostMetric.scrollingAndDecelerationMetricと、対象アプリを指定したXCTCPUMetric・XCTMemoryMetricでスクロール区間の時間・CPU・メモリを測り、メニューからの本文コピーと長文表示のUI回帰も確認する。Simulatorで取得する区間時間は実機のフレーム落ちや修正前後の改善率とは別に記録する。

Coreでは写真の有無の一括取得、削除済み写真の除外、読み込み件数を維持したTimeline再構築、スキルのSQLite・JSON往復、旧JSONからの設定保持、空配列による全オフ、v26→v27移行、スキルの生成への反映と会話抜粋の上限を確認する。UIではペルソナのスキルをオン・オフして保存後に開き直す。

## 独立したAWS基盤

`CloudBackend/`の変更ではiOS Simulatorを起動しない。`CloudBackend/README.md`の手順で、Motoによる認証・DynamoDBトランザクション・排他lease・投稿制限・資料取り込みのテスト、cfn-lint、管理ページのJavaScript構文検証を行う。開発用依存は`CloudBackend/requirements-dev.txt`を使い、一時venvに隔離する。実AWSでは構築先を照合し、CognitoのMFA必須、管理ページのHTTPS/CSP、未認証APIの拒否、CORS、初回停止状態を確認する。所有者ログインと外部AIの実通信は、モック検証と区別して記録する。

## Macペルソナ管理

`swift test --package-path PersonaStudio` で編集・保存・再読み込み、UUIDとアイコンの保持、不正な@ID・重複@ID・詳細項目の拒否を検証する。画面では既存JSONを開き、名前・指示・アイコンを変更して保存し、再度開いて内容を確認する。

ペルソナの発話の長短は `PersonaTests` で100通りの抽選値に対する35/45/20の分布と、全3候補が返信・投稿・ニュースのpromptへ届くことを確認する。実通信では相づち／雑談／詳しい説明の依頼を使い、人物像・明示的な長さの指定・内容の充足を維持できるか確認する。比率は指示候補の比率であり、生成結果の文字数の保証ではない。

## クラウド運用サマリー

バックエンドの36テストにはapp summaryの空状態・生成後の集計・最新実行・秘密値と本文の除外・scope／別所有者拒否・PUT拒否・IaC routeのscopeを含む。`CloudSettingsView`の変更は実機向けbuildで検証し、実機では稼働／件数と管理画面の一致、更新失敗時の取得日時、人物一覧と指示の展開、ログアウト時の非表示を確認する。サマリー取得でAI生成が起動しないことを保つ。

## 公式窓口と共有ニュース

バックエンド44テストは、集合のUUID・アイコン保持、9人追加と移行再実行の冪等性、集合不足時の部分追加拒否、通常人物更新時の所属・ニュース対象保持、scope拒否を含む。ニュースは固定URL以外とredirectの拒否、1回4ページ以内、発表日・14日鮮度・訂正優先、6時間枠の多重取得防止、失敗／8時間超過／使用済みの除外、ニュース根拠の保存と使用済みの同時確定、見送り時の未消費を検証する。

実機は通常同期後に35人へ増え、グループ公式窓口・個人アオ等の役割をAWS人物設定で確認する。端末で未編集の公式窓口設定は受信し、両側編集は保留されることを確認する。ニュース取得状態は運用サマリーで確認する。追加のSimulatorを作らず、実機向けbuildでコンパイルする。

## ペルソナの称号と関連資料

一覧・プロフィールでroleの称号が表示され、空欄ならバッジを表示しないことを確認する。編集画面で初期3人の役割を選び、称号・スキル・「情報の使い方」を確認して保存し、再編集で保持されることを確認する。名前・@ID・人物像が保持され、キャンセルで変更が保存されないことも確認する。バックエンドの`test_document_relevance.py`は関心が空・無関係な資料の除外、関連資料の順位と最大3件を検証する。

## 近未来ワークスペースUI

ホームのNavigation titleは`SecondBrain`とし、UIテストの既存期待値も同名へ更新する。導線のaccessibility identifierは維持し、ダッシュボードの人数・クラウドタイルには独立identifierを持たせる。実機ではホームの本文・投稿者・@ID・既存投稿、AI機能のカードと主要導線、クラウドの件数・取得日時・詳細の折りたたみを確認する。Dynamic Typeのaccessibilityサイズでは指標グリッドが1列になる。追加の連続アニメーションや常時API pollingは導入しない。

今回の外観変更は実機向けbuildと目視確認で検証した。最新UIテスト全体、全テーマ・Light/Dark・アクセシビリティ文字サイズ・VoiceOverの網羅操作は未実施。

## 人物別の参照許可と専門分野の外部検索

Coreの`personaDocumentAllowlistFiltersBeforeLimitAndRoundTrips`でLIMIT前の資料絞り込み、空・存在しない選択の除外、設定往復、旧JSON読込を検証する。バックエンドは参照設定の保存・省略時保持・全解除・競合・scope・存在しないIDの拒否、未選択資料の非送信、公開テーマだけの検索送信、ドメインと引用の検証、失敗時の非投稿・再試行なし、検索使用量と出典の保存を検証する。

実機ではAWS人物一覧から「参照資料・専門分野の外部検索」を開き、資料・公開テーマ・ドメインを保存して再度開けることを確認する。iCloudは資料選択後の返信previewで許可外の資料がないことを確認する。新規設定で外部検索を自動有効化しない。

## フラットなフィードと下部返信欄

通常のホームでは条件説明を省き、検索・投稿者指定・全返信表示中だけ`homeTimelineFilterStatus`を表示する。投稿はアバター、名前、@ID・時刻、本文、返信操作、薄い区切り線の順に表示。メニューからの本文コピー、写真表示、全文表示、投稿メニューと既存identifierを維持する。写真は一覧から直接拡大できる。

会話詳細では`writeReplyButton`を下部に固定し、開くと`humanReplyComposer`へfocusする。閉じる操作と既存の送信確認を維持し、投稿成功後の一覧復帰も変えない。指定Simulator・並列無効で`testWriteReplyOpensFocusedComposerAndPostsReply`、`testSearchOpensResultAndNavigatesToThoughtDetail`、`testMentionedAIAutoRepliesAndReplyTargetsSelectedPost`が成功。負荷確認は同じSimulatorで`testPhotoTimelineScrollsAcrossPagesAndKeepsTextCopy`を1回実行する。Simulatorの指標を実機での改善率として扱わない。

## 長期認証とAWS費用

バックエンド全テストに加え、`node --test CloudBackend/tests/test_admin_auth.cjs`（Node 18以降）を実行する。このMacのPATH先頭Node 16では対応しないため`/opt/homebrew/bin/node`を使う。費用は24時間共有キャッシュ・再取得・失敗時の過去値保持と取得不能表示・月境界・decimal集計・ページ超過拒否・APIだけの請求閲覧権限を検証する。Web認証は期限切れからの更新、並列リクエストの共有、通信断でのrefresh token保持、認証拒否での削除、ログアウトと更新の競合を検証する。

実AWSではCognitoの管理Web30日・iPhone365日・access token15分、正規所有者のスマホ取得→API→Cost Explorer→費用snapshot保存を確認する。Cost Explorer照会を画面更新ごとに重ねない。長期間経過の実証と、設定・更新処理の検証は区別する。

## 階層ハッシュタグ

`ThoughtTagTests`で手動付与5個の上限・上限時の重複の冪等性・未使用master非作成・人間投稿の自動付与なし・キーワード分類の上限と無関係語の除外・AI投稿/返信のSQLite永続化・タグを全解除した状態の保持を検証する。`CloudPostTests`は新規取り込み時の分類と、再取り込みで解除済みタグが戻らないことを確認する。

画面ではホームのフィルターメニュー→「タグで探す」→ジャンルの展開→細分類／ジャンル全体→投稿詳細を確認する。編集で候補の追加、独自の細分類、上限エラー、削除、再表示後の保持と、最大文字サイズでのタグ表示を確認する。2026-11-19はCore200テストと指定Simulator向けbuild成功。その後Vesperaへ上書き導入し、ホーム／詳細のタグ表示、候補追加／解除、再起動後の保持、親ジャンル・細分類検索、結果から投稿詳細、新規AWS投稿への自動付与を実画面で確認した。親タグを外して細分類だけの状態でも親ジャンル検索に含まれることを確認。確認用の付与は解除し元へ戻した。最大文字サイズの確認は未実施。

過去AI発言の補完は`historicalAITagsPreserveManualTagsAndOnlyRunOnce`で、人間・削除済み・分類語なしの除外、手動タグ保持、最大5個、投稿の内容・日時不変、補完前snapshot、再オープン後の再実行防止と解除状態の保持を検証する。2026-11-19はCore全201テスト成功、Vespera実機build・上書き成功。端末snapshotの前後照合で60件へ151リンク追加、既存thought全項目・全既存タグリンク保持、人間／削除済みへの追加0件を確認し、実画面で過去の音楽投稿のタグ検索を確認した。

## 本文末尾のタグ・通常テキスト表示

一覧・投稿詳細・タグ検索結果でタグが本文直後に左詰め表示され、文字幅で自然に折り返すことを確認する。本文のタップで選択カーソル・キーボードを出さず、投稿メニューの「本文をコピー」は引き続き使える。タグのタップは検索へ遷移する。2026-11-19は実機向けbuildとVesperaへの上書きが成功し、ホーム・タグ検索・詳細の表示、本文タップ、本文コピーメニューの操作を実機で確認。UIテストの旧範囲選択期待値を通常表示へ更新したが、今回はSimulatorテストを実行していない。長文全文・最大文字サイズの実画面確認は未実施。

## 深掘りリプライ・保存・関連ニュース型AIレター

Coreの`SavedPostsAndAILetterTests`で、ブックマークの冪等性・保存順・再起動・論理削除除外、v27→v28の投稿/タグ保持、レターのTimeline非混在・根拠/既読の往復・同じニュースの一意性、48時間境界・未来/古い発言除外・0.97未満の見送り・根拠ID検証・判定予約の重複と24時間3件上限・関心履歴の再読込を確認する。2026-11-19のCore全206テスト成功。

指定Simulatorで以下を確認する。隔離Memory/SQLiteとMockを使い、本番レターを捏造しない。

- `testBookmarkCanBeSavedAndRemovedFromSavedPosts`: 投稿下しおり→保存一覧→解除→空状態。
- `testReplyIconOpensHumanComposerAndAIRepliesToFollowUp`: AI発言の「詳しく聞く」→宛先入り入力欄→本人質問を送信→会話に留まって対象AIの返答を閲覧。ホームの深い返信の折りたたみに依存しない。
- `testPrivateLetterInboxMarksReadAndKeepsLettersOutOfTimeline`: `--ui-testing-letters`の独立SQLiteでレター非混在・新着・既読・根拠/理由・関心履歴。

実機では保存アイコンと解除、深掘り入力へのfocus、専用タブ、通知許可状態を確認する。自然発生の高適合ニュースによる本番レター・バックグラウンド実行機会・通知の実到着は、fixtureの成功と区別する。APNs即時プッシュは未対応。


## 投稿別の閲覧数

`ThoughtViewTests`でv28→v29の既存本文保持、投稿IDの重複と同一処理再送の排除、別処理の加算、3種の内訳、再オープン、削除済み・存在しない投稿の除外、AWS累計の再取得／古い値による非増加・非減少を確認する。バックエンドではAPI失敗前の走査記録、同じslotの再実行で非加算、不正UUIDと書き込み・scope拒否を検証する。

手動UI確認では、画面内で700ms待つ→目アイコンの加算・内訳、30秒内の往復で非加算、AI会話対象・過去発言・学習元の加算、通常同期でAWS累計の反映を確認する。遮蔽・読了の測定や全端末合算は対象外。

## 返信元プレビューと会話の繋がり

`testReplyOriginPreviewOpensExpandedConversation`は、隔離Memory+Mockで本人投稿→AI返信を作り、一覧の返信元プレビューに原文が含まれること、タップで投稿詳細へ遷移すること、元投稿が最初から展開されること、元投稿の選択でその返信一覧へ戻れることを確認する。実機では長い原文の2行省略・投稿者名/@ID・タップ領域を確認する。削除済み返信元は本文を出さずプレースホルダーにする。

2026-11-19の返信元プレビュー専用UIテスト・実機buildは成功。Vesperaで実際の本人返信のプレビューをタップし、元AI投稿・本人の質問・後続AI回答が同じ画面に出ることを確認。テスト端末の作成/削除0、XCTestDevices残容量12KB。

## 自分の投稿へのAI返信通知

`AIReplyNotificationTests`で、本人の投稿に対するAI返信だけが対象になること、AI同士/他人/人間返信を除外すること、本文なしの通知payloadの往復、不正UUID・異なる通知種別・自己参照の拒否を確認する。Core全210テスト成功。

`testReplyNotificationColdLaunchOpensConversationAndCanContinue`は独立Memory repositoryの`--ui-testing-reply-notification`を使い、通知タップの保留情報からアプリを開き直した状態を再現する。届いたAI返信の詳細、展開済み元投稿、返信操作と対象AIへの宛先入り入力欄を確認する。指定Simulator・並列無効で成功。OSバナーの実表示・タップは実機確認と区別する。

2026-11-19のAI返信通知は、Core210件と通知起点の会話復帰UIテストが成功。実機ではOS許可と返信通知オン、本人質問へのAI応答保存、通知台帳1件（OS通知登録成功）を確認。実通知のタップはデスクトップ更新による中断と画面操作ツール喪失で未確認。確認用投稿2件を保持した。

### 実機通知タップ・確認用投稿の後片付け

2026-11-19にVesperaの実際のOS通知センターでSecondBrainの通知をタップし、対象返信・元質問・宛先入り返信欄を確認した。実機専用PhysicalReplyNotificationVerificationTestsは通常skipし、本人が依頼した検証時だけSB_PHYSICAL_NOTIFICATION_TEST=1と、返信ID/対象2投稿IDを一時xctestrunのEnvironmentVariablesへ設定する。通知の元質問は2番目の対象IDに指定する。通常のSimulatorテストやCIで実データを操作しない。

Debugの検証起動引数は保存済みAI返信だけを使い、新規投稿/生成を行わず実際のOS通知を再表示する。通知の件名が非表示でもプライバシー設定を変更せずSecondBrainの通知セルを選択する。削除テストは指定2件のIDと確認文を照合し、アプリの通常の削除確認を通す。最後に検証通知だけを片付け、通常起動へ戻す。実行後はbackupの前後を照合して2件以外の投稿が不変であることを確認する。

## AIレター通知の直接表示

`testLetterNotificationOpensSpecificLetterOnColdLaunch`は独立SQLiteの`--ui-testing-letter-notification`で複数レターを作り、最新ではないレターの通知IDを指定する。起動直後にその本文が直接開くこと、受信箱へ戻れること、そのレターだけ既読になること、通常の一覧から再表示できることを確認する。`testPrivateLetterInboxMarksReadAndKeepsLettersOutOfTimeline`で既存の受信箱・既読・関心履歴も回帰確認する。本番の受信箱にはテストレターを追加しない。

## 費用の明示取得

費用GETとapp summaryは、未取得・期限切れのどちらでもCost Explorerを呼ばないことをテストする。専用PUTだけが照会し、24時間以内の再操作は共有キャッシュを使う。notes／不適切なscope／別所有者では照会前に拒否する。画面表示と通常更新で費用取得日時が変わらないこと、専用ボタンと取得日時の説明を実機で確認する。ログ保持・監視資源に変更を混ぜない。

2026-11-19はAIレター直接表示と受信箱の2 UIテスト成功、実機向けbuildとVesperaへの上書き/通常起動成功。本番受信箱にレターを捏造せず検証した。実際の本番AIレター通知のOSタップは今回未実施。


## 複数画像・創作文体

`ThoughtMediaTests`で最大4枚・5枚拒否・途中失敗の原子的rollback・再オープン・削除後非表示・Humanの複数写真と旧1枚目の互換・v29移行時の旧写真保持・ニュース除外と創作文体を確認する。`testFourImagesOpenSelectedImageFullscreenAndClose`は`--ui-testing-gallery`の隔離SQLite＋4色画像で2×2表示から4枚目を開いて4/4を確認し、閉じるボタンの44pt領域の端から閉じる操作、1枚目の再表示・ダブルタップ拡大後の閉じる操作を検証する。バックエンドでは4000文字境界・短文/長文/文学的形式・ニュースの非脚色・公式hostのog:image許可とHTTP/別host拒否を検証する。

実運用では創作系の新規AWS投稿を同期し、本文先行→画像到着、画像失敗でも本文維持、1〜4枚設定、端末24時間4枚の上限、ニュースには生成しないことを確認する。記事の画像が許可hostにない場合は文章のみでよい。最大4枚と1日の合計4枚は別の上限である。


## AWSでの画像付き投稿

バックエンドで、アプリ同期なしの2枚付き投稿確定、正規app画像取得、改ざん・範囲外・他scope・書き込み拒否、生成失敗時の本文保持、24時間上限/時計巻き戻り、重複slotの非再生成、公開直前の人物停止時のS3 cleanup、画像設定のrevision・通常編集時の保持を確認する。CoreのCloudPostTestsは旧metadataなしの互換、画像indexの連番とSHA形式を確認する。実通信は次の創作系の定期投稿を、アプリを開かずに待ち、S3/POST_MEDIA/投稿metadataの整合と通常同期後の4枚ギャラリーを確認する。mock画像APIの成功と本番の実画像生成成功は区別する。


AWS画像投稿の実通信を確認する場合は、通常の上限を維持したWorkerの`kind=image-test`・request UUID・有効創作personaIdを使い、画像1枚だけを生成する。IAMからのイベント専用でHTTP APIへは公開しない。同一requestはjobで冪等、本文は検証用の固定文で本文生成APIを呼ばない。既存Scheduler実行roleの1回Scheduleを使う場合は再試行0・完了時自動削除にする。実機の生成前後の非起動、POST_MEDIA/S3とSHA、起動後の通常同期・画像表示を確認する。使用量を公式単価と照合し、請求確定額とは区別する。

## AIブログ・休止

バックエンド全テストで深夜の生成前休止、類似投稿→1時間休止→記事確定→6時間休止、同枠の非再生成、通常投稿への非混在、記事APIのscopeと書き込み拒否、HTML注入のescape、不正形式拒否を確認する。iOSは指定Simulator向けbuild。実機の5タブ・記事一覧・読込追加・HTML表示・ログアウト時非表示と実AI記事品質は別途確認。


`CloudPostTests.onlyExplicitRevokedRefreshTokenRequiresAnotherLogin`はHTTP400/invalid_grantと通信・429・5xx・invalid_client等を区別する境界を確認する。実機では保存済み認証がある状態で再起動/復帰し、再ログイン操作なしの投稿・画像同期、取得済みJPEGのAWS側SHA一致と全画面表示を確認する。ロック中のKeychain取得不可を未保存・失効と同一視しない。

## 管理Webの肩書き・紹介編集

バックエンドのpersona_display系3テストで保存・改名・旧app PUTの省略時保持、revision競合、不正型・長さ・空欄・制御文字の拒否、archive・画像設定保持を検証する。ブラウザでは人物詳細の肩書き（10文字）・紹介（18文字）を保存し、一覧・再読み込み・再編集後の保持を確認。名前／紹介の2行枠・2〜7列の寸法を保持する。人物像・口調と別のWeb一覧用情報であり、保存でAI生成しない。


AIブログ画像は、通常の創作対象外の人物にも1枚だけ生成されること、本文・画像metadataの原子的保存、認証画像APIと記事のSHA一致、画像生成失敗時の非公開、人物停止時のS3 cleanupをバックエンドテストで確認する。ブログ専用画像枠と通常投稿画像枠が相互に消費されないことも確認する。実機では一覧のトリミングされたサムネイルと、本文の同一画像・末尾までのスクロールを確認する。

## 管理Webの運用状況

GET /v1/status?operations=1のみ運用サマリーを追加取得する。operations系テストで停止条件・夜間休止・人物休止・lease・投稿/記事の最終保存・先頭ページ外の失敗・500件上限・秘密値/本文除外・読み取りによる試行未消費・通常statusへの影響なしを確認する。ブラウザは「概要・設定」の状況更新、最終保存・直近エラー・取得日時・履歴範囲、履歴へ移動、広い人物編集モーダルを確認。過去の失敗と現在の停止、人物担当ONと全体状態を混同しない。

## 管理Webの人物別実行履歴

/opt/homebrew/bin/node --test CloudBackend/tests/test_admin_history.cjs CloudBackend/tests/test_admin_auth.cjsを実行する。成功（投稿/記事）・失敗・見送り（本文なし/類似/中止）分類、理由表示、追加ページの重複排除、更新時の置換、取得失敗時の再試行用cursor保持を確認する。ブラウザは人物＋結果の組合せ、該当なし、過去履歴追加、人物詳細からの導線を確認。絞り込みは取得済み履歴が対象であり、未読込と全件読込完了を区別する。

## 管理Webの人物別画像設定

admin_image_settings系テストで通常人物PUTのgenerateImages/imageCount往復、旧PUT省略時の保持、app画像設定との共用、revision競合、不正な片方だけの指定・bool/数値型・0/5/小数の拒否、所有者拒否、保存時の非生成を確認。ブラウザでは枚数変更→OFF→保存→再読込、ONへ戻す→保存→再読込を確認する。OFFでも枚数は保持。既存の全体24時間4枚・通常投稿の創作系判定は変更しない。ブログヘッダーは別仕様。

## 管理Webの投稿詳細

test_admin_post_images系で管理scope・所有者照合、app画像との同一データ、別scope/別所有者/書込/範囲外/未保存画像の拒否、改ざんSHA検出、閲覧による生成・投稿・閲覧数書込なしを確認する。node --testにtest_admin_posts.cjsを加え、危険URL拒否・ページ重複排除・取得失敗時のsnapshot/cursor保持を確認。

ブラウザでは人物絞り込み、過去投稿追加、本文・画像・参照元の保存snapshot・モデル/トークン使用量、未記録情報の表示、小画面、詳細の閉じるを確認する。絞り込み対象は読込済み投稿。画像は詳細表示時にのみ認証付きで取得し、失敗時は再取得可能。参照のHTMLや生成本文を実行しない。


## 毎日1記事・ブログ専用画像枠

日次Workerで、通常投稿200試行と通常画像4枚を使い切っていてもブログ本文・画像が生成され、通常カウンターは不変であることを確認する。人物休止中の日次生成、同日2回目の非生成、JST日付更新、同じ時間の重複拒否、画像失敗→次時刻成功、3試行後の停止、lease競合での非消費、全体OFF、9〜23時の生成枠、類似投稿起点との日次公開上限の共用をMotoで検証する。配布物は本番基準版との差分と一致する隔離コードで検証し、他の未反映機能を混ぜない。

## 管理Webの資料と人物の対応

test_admin_documents.cjsで資料検索＋選択済み絞り込みの組合せ、選択状態を変えずに絞り込めること、登録操作元の表示を確認する。バックエンドdocument_provenance系で管理/notes経由、送信された作成者情報の無視、作成者の保持、更新競合、旧資料の作成者未補完、machine操作元を確認する。

ブラウザでは資料カードの許可人数・人物名と人物編集への導線、タイトル/パス検索、選択済み表示と件数、未記録の作成者/更新者表示を確認。テストのために既存資料の参照許可を本番保存しない。登録者情報は原文の著者とは別で、導入前の未記録値を推測で埋めない。

## 管理Webのペルソナ設定JSON

test_persona_backup.pyで書き出しの項目限定、認証・owner/scope、プレビュー非書込、追加/上書き/対象外人物保持、フォロー/投稿不変、件数上限、形式/重複ID/参照資料/詳細UUID/認証情報拒否、変更なし非書込、ファイルやrevision変更の再確認、適用直前の競合による全件rollbackを確認する。復元ログも同じtransactionに含める。

ブラウザではJSONダウンロード→ファイル選択またはJSON貼り付け→差分確認→チェック前に適用不可→適用→再読込を確認する。管理専用format secondbrain-persona-settings/version1、1〜50人・3MB。元JSONに含まれない人物は削除しない。投稿・資料本文・フォロー・APIキーは復元対象外。人物像/アイコンを含むJSONは公開しない。検証で表示文を変更する場合は元ファイルから戻してから終える。

## rolling backupの集約

`swift test --filter RollingBackupTests`で連続保存の即時commit、flush時の2世代・写真・削除状態の復旧、変更なしでの非更新、snapshot／世代copyの容量不足相当の失敗と再試行、解放時flush、5秒の期限を後続保存で延長しないこと、閲覧数だけの変更のflushを確認する。バックアップ本体は別のread-only SQLite接続でも照合する。既存`sqliteKeepsOnlyTwoRollingBackups`は明示flush後のファイル数を確認する。外部完全backup／restoreは`ExternalBackupTests`で従来の即時snapshotと復元整合性を確認する。

実機の背景移行・OSの実行期限・ロック・強制終了・同期中のスクロール・大きいDBの書込量は課題表`PERF-QA-03`で一括確認する。Coreの遅延実行テスト成功をiOSの実行時間保証や強制終了試験と扱わない。

管理JSON APIのPOSTは、既存管理Web origin限定のCORS許可を確認する。2026-11-20の本番実証は貼り付け経由で実施。ファイル選択の自動操作はChrome拡張のファイルURL権限がなく未確認だが、共有のJSON解析処理はJSテストで確認した。

## 日次上限の保存整合性・AI入力予算

`swift test --disable-sandbox --filter 'NewsPublicationLimitTests|AIRequestInputBudgetTests|AIAPIUsageTests'`は実機・Simulatorを使わず、一時DBとモックで検証する。日次20件、再オープン、別接続が古い件数を見た場合、保存失敗rollback、削除後の件数、人物別・日付境界、全6profileの入力境界、結合文字のUTF-8上限、Provider・保存callback未呼出し、送信前中止の利用状況分類を確認する。

`python -m unittest discover -s CloudBackend/tests -p test_ai_input_budget.py -v`で本文＋指示の合計、JSON全体のbytes、予算超過時のSecrets Manager／外部通信未呼出し、正常時の入力不変を確認する。外部AIへ実送信しない。

2026-11-20: Swift全233件・最終関連14件、バックエンド全113件成功。指定Simulator向けbuild成功。実機の導入・表示・通常操作はIOS-QA-03で後日まとめて確認する。新しい上限は本番未配布。旧ニュースの端末自動投稿をこの検証のために再有効化しない。

## 手動保存の非同期化

`swift test --filter 'ThoughtTimelineTests|ThoughtHistoryTests|ThoughtMediaTests|PersonaTests|personalMemory'`で通常投稿・メンション・返信／続きの関係、写真1〜4枚の原子的保存と不正画像時rollback、記憶の共有先・承認・編集・削除・生成時snapshotを確認する。アプリ側の`async`呼び出しとSwiftUI stateはSimulator向けbuildで型検査する。保存commitと表示再取得失敗の区別、連打、保存待ちの画面終了抑止、同期やページ追加との競合は`QUALITY_BACKLOG.md`のPERF-QA-07で実機一括確認する。

## 管理Webの費用・使用量

`test_usage_dashboard.py`でJST月初/7日/30日、期間外・未来の除外、本文/検索の非二重集計、未記録、削除済み/0件の人物、ページ上限/Projection、admin所有者とscope境界を検証。`test_admin_usage.cjs`で人物別合計・安全な名前表示・欠損/上限表示・失敗時の旧集計消去を確認する。本番では正規ログインで3期間・人物絞り込み・再取得を確認。生成や有料費用照会を検証用に起動しない。2026-11-20は本人指定で実機確認なし。

### AI別概算費用

`test_usage_dashboard.py`はLuna/Terra混在、本文＋検索、キャッシュ控除・全キャッシュ、内訳なし、単価未対応/モデル未記録/欠損、不正キャッシュ（負・真偽・超過・文字列）、入力272000境界を検証する。`test_admin_usage.cjs`は人物絞り込みの概算合計、未計算/一部/0/微小額、モデル/確認日・仮定件数の表示を確認する。料金変更時は公式モデルページでStandardの入力/キャッシュ/出力・長文倍率を再確認し、token_pricing.pyの単価と確認日を更新して同テストを実行する。実機確認は不要。

## AI準備と生成済み結果の保存再試行

`swift test --filter AIPostDraftTests`で、通常投稿の生成後にはまだ投稿がなく、DBのINSERT拒否でpublishが失敗しても同じ下書きの本文・ID・来歴を保存だけ再試行でき、client呼出しが1回のままであることを確認する。ニュースはこの手動下書き経路へ入れずAPI呼出し前に拒否し、既存の引用検証／重複排除の経路で検証する。

通常のCore回帰ではPersona、返信previewの鮮度・重複拒否、Usage、記憶の共有／関連検索、資料検索、日次／週間要約、ニュース日次上限を確認する。SwiftUIの準備中の離脱・入力・連打・保存だけ再試行・取消後の状態反映・スクロールは課題表PERF-QA-08で実機一括確認。端末の自動投稿は本人の依頼なく有効化しない。

## 用語統一の実画面確認

用語表を基準に、指定SimulatorをDevice HubのInfoでUDIDまで照合して確認する。最新buildは既存アプリへ上書きし、初期化しない。投稿入力は送信せず、設定は閲覧のみとし、見出し・空状態・状態メニュー・読み上げ文言を確認する。0投稿・0AIや未ログインで表示できない本文・詳細は未確認として記録する。本番管理Webは表示確認とソース修正後の配布を区別する。結果と残件はQUALITY_BACKLOG.mdのUI-20とsessions/2026-11-20-terminology-visual-check.mdを参照。

## 資料検索状態・確認済み記憶・AI保存の背景化

`swift test --disable-sandbox --filter 'KnowledgeRetrievalStatusTests|PersonalMemoryRetrievalTests'`でフォルダ未選択・更新中・索引未準備・許可なしのとき検索が実行されないこと、検索失敗／該当なしの区別、許可外資料の再除外、参照根拠がないときのUsageフラグを確認する。記憶は13件目以降の関連記憶、最大12件・各2,000文字、共有先・承認・作成／更新時刻、挨拶の新しい順fallback、SQLite再取得と原文不変を確認する。

2026-11-20: 全Core244件成功。指定iPhone 17e Simulatorの`testAIPostReturnsHomeAndPreservesProfileNavigation`と`testReplyIconOpensHumanComposerAndAIRepliesToFollowUp`の2件成功。Memory／Mockで確認し外部AIへ送信しない。testでは並列NO・workers1・同時destination1を指定した。AIブログと入力上限表示は純粋なファイル分割後にもアプリbuildで確認する。

資料の実iCloud状態と失敗の表示はIOS-QA-04、記憶の画面・出所はIOS-QA-05、AI保存中の連打・失敗・通知・競合はPERF-QA-08で後日一括確認する。Core／Simulator成功だけで実機確認を完了扱いにしない。

### 画像・Web検索料金

集計テストは画像3枚のバッチを1回だけ加算、旧記事POST_MEDIAの読込と固定モデル推定、内訳なしの未計算、画像キャッシュの種別・合計の整合、出力混在拒否、検索回数0/複数/負/真偽/欠損、複数記録の合算、APIのtool_usageと出力件数が異なる場合、画像GetItem最大100件を確認する。Workerの画像テストで投稿にモデル/usage/バッチ枚数が残ることを確認する。管理JSは人物フィルター時の本文/画像/検索/合計を照合する。テストはモックのみで生成・有料検索を呼ばない。本番検証も保存済み集計の閲覧に限り、実機確認は行わない。

## 管理Webのナビゲーションとシステム構成

`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin_*.cjs`で既存機能と画面切り替えを検証する。`test_admin_navigation.cjs`は全メニューのパネル対応、単一表示、現在位置、見出し・説明・フォーカスの更新をAPIなしで確認する。ブラウザでPCの左メニューと狭幅の折り返し、構成図の縦並び、AI一覧・費用表を確認する。構成説明は`CloudBackend/infra/template.py`と`src/`を照合し、ライブ稼働情報として扱わない。

## 投稿削除・タグ編集のSimulator回帰

`ThoughtFlowUITests/testPostCancelDeleteThenConfirmDelete`は投稿・削除キャンセル・削除確定を確認し、非同期の削除完了を待つ。システム確認ダイアログはキャンセルボタンがあれば押し、ないポップオーバー形式では外側タップで取り消す。確定はconfirmDeleteButtonのfirstMatchで検出する。`testAddsTagShowsItOnTimelineAndOpensTaggedThoughtDetail`は「知識・学び/確認用話題」の追加、ホーム表示、タグ一覧から詳細への遷移を確認する。外部AIは呼び出さない。タグ解除・同期競合・失敗時の入力保持の実機確認はQUALITY_BACKLOGのPERF-QA-05／07に残す。

## ナレッジ操作と画面初期読み込みの背景化

Core回帰ではKnowledgeDraftTransition、savePromotedKnowledgeの原子的保存、品質候補、参照資料のキャッシュ・索引、ReflectionSave、写真・投稿・記憶・ブックマーク・レター・分析／使用量の永続化を確認する。`swift test --skip RollingBackupTests`で既検証の遅延backup試験を繰り返さず全体回帰を実施できる。データ境界に変更がある場合は該当テストを追加して実行する。

SwiftUI state・要求IDによる旧結果の破棄・検索／日付／期間の切替、編集失敗時の内容保持、GitHub成功後の端末保存だけ再試行、通知からのレター読込、初回のブックマーク操作制御は`QUALITY_BACKLOG.md`のPERF-QA-09で実機一括確認する。ビルドとCore成功をこれらのUI確認済みとは扱わない。端末や本番DBを破損させず、失敗注入・復元は隔離データで行う。

## 生成から復元までの複合回帰

`WorkspaceRestoreIntegrationTests`は隔離した一時SQLiteと呼出し回数を数えるモックAIを使用。生成時非保存と明示publish、本人写真2枚・生成写真、会話の返信関係、生成metadata、タグ・ブックマーク、削除済みニュース台帳を外部backup→stage→起動時復元で検証する。復元先の旧投稿とbackup後の追加変更が含まれないこと、二重適用の無害性、復元後の同じAI返信・ニュースの拒否と追加AI呼出しなしも確認する。写真はDB保存形式を満たす小さなfixtureで、実画像デコード・Files権限・iCloud通信・復元画面操作の検証とは区別する。

関連実行例: `swift test --disable-sandbox --filter 'WorkspaceRestoreIntegrationTests|WeeklyReviewTests|ExternalBackupTests|NewsPublicationLimitTests|ThoughtMediaTests'`。Simulator不要。次週プランの端末操作確認はQUALITY_BACKLOGのPERF-QA-09を参照。

## 月額の概算予算

`test_monthly_budget.py`は設定schema・owner/scope・revision競合、80%警告/上限一致/超過・増額/OFF/JST月替わり、個別本文/検索/画像費用・バッチ非重複精算、未知単価/通信失敗/精算pending・lease所有者・保存直前の設定変更、全Worker種別の呼出なし停止、未完了応答usageの精算、旧seed/計測済み除外/取得上限、本文生成で上限を超えた後の画像未呼出と本文保存を検証する。外部通信はモックにする。

`test_admin_budget.cjs`は警告/停止/OFF・超過率/進捗上限・取得失敗時の古いrevision破棄を確認。本番では元設定を控え、警告帯/上限超過を表示できる金額で一時保存し、概要の停止理由を確認した後に元のOFF状態へ戻す。検証のための有料生成は呼ばず、実機確認は行わない。

2026-11-20のタグ別一覧背景化後は、同UIテストでタグ追加から背景一覧取得・投稿詳細まで確認する。共通のopenComposer helperは存在確認に加えてisHittableを待ってからtapする。読込失敗／古い結果破棄／ジャンル配下の複数話題はPERF-QA-05へ残す。次週プランの生成準備・使用量保存の背景化はWeeklyReviewTestsの4件でCore回帰を確認し、端末での取消・操作感はPERF-QA-09へ残す。

## 起動時DB準備と復元失敗の保全

`swift test --filter 'ThoughtDatabaseStartupTests|ExternalBackupTests'`で、背景executorでの起動、restore適用前のRepository未生成、初回／再open、旧JSON、正本／候補破損時の保全、marker有無を問わない退避残留の停止、元DB／WAL移動失敗、復元確定前の失敗と候補を残した再試行、確定後の掃除失敗でも設置済みDBを消さないことを確認する。古いschemaを模すfixtureは後から追加されたtableも除去してからuser_versionを下げる。

通常起動のMainActor state・進捗／失敗／再試行・sceneやbackground taskの重複・通知・冷起動性能は課題表PERF-QA-10で確認する。既存の注入済みUI fixtureは同期setupなので、その成功だけを通常起動の非同期準備確認とは扱わない。実データの削除や破損注入はせず、隔離build／fixtureで行う。

## Web投稿・AI会話とiPhoneでの閲覧

`python -m unittest discover -s CloudBackend/tests -p test_workspace.py -v`で所有者・scope、旧取得経路の保持、再送・衝突・ページング、別会話の除外、返信の重複抑止、失敗・lease使用中・予算・手動日次上限を確認。`node --test CloudBackend/tests/test_admin_workspace.cjs`で通信失敗後の入力・ID保持、reload後の元の返信先・AIの復旧、HTMLを実行しない描画、入力上限を確認する。`swift test --filter CloudWorkspacePostTests`で既存ローカル投稿保持、由来の衝突、返信関係、soft delete後の再取得、cursor復元、schema v30からの追加移行を確認する。

ブラウザのローカル模擬環境では通常投稿→AI会話→継続送信・狭幅を確認。実AWSでの画面表示・未認証拒否、実OpenAI生成、実機iPhoneへの導入・通常同期はそれぞれ別の検証として記録する。実機データは初期化しない。

`test_admin_workspace_modes.cjs`でアプリ／管理ごとのメニュー分離、管理画面の復元、左右キーによるタブ移動を確認する。

## AI設定差分同期とS3画像

- `python -m unittest discover -s CloudBackend/tests`（既存のCloud用venvを使用）
- `node --test CloudBackend/tests/*.cjs`
- `swift test`（Coreのみ。Simulatorを増やさない）
- `CloudBackend/infra/template.py`の`template()`出力をJSONへ保存し、`cfn-lint`。
- 指定Simulator向け`xcodebuild ... build CODE_SIGNING_ALLOWED=NO`。

`test_persona_sync.py`はmotoで原画像・旧形式書出し・移行前プレビュー無変更・改訂競合・S3障害・未処理BatchGet・同一UUID再作成を検証する。Coreは一括失敗のロールバック、31→32移行、投稿・画像の保持、同期状態と画像なし参照設定の復元を検証する。管理JSは可視画像取得・共有キャッシュ・改ざん拒否を検証する。本番データ移行と実機の通信量／表示確認は未実施。


### 2026-11-20 S3画像の本番・実機確認

`test_admin_api_retry.cjs`はGETだけの一時制限／通信失敗再試行、3試行上限、書込・認証失敗の自動再送禁止を確認する。`test_admin_persona_icons.cjs`は遅延取得・hash照合・重複取得抑止・一時制限からの復帰を確認。`InfrastructureTests.test_persona_batch_sync_has_table_scoped_runtime_permission`でAPIだけのTable限定BatchGetItem権限を検査する。

本番では45カード全件の画像読込・重複0・横はみ出し0、390px幅のカードを確認した。実機は通常同期後のrolling backupを読み取り、schema32・quick_check・45人分の原JPEG SHA-256一致で検証。実データを変更する手動確認は作成した検証用3投稿と1記憶だけを後片付けする。XCUITestの実機認証失敗は未実行とし、成功したbuild・手動操作と分ける。


### 通常投稿の画像抽選

`test_image_probability.py`で10%の境界、同一投稿の同じ抽選結果、明示ONの公開情報担当、OFF・不正確率・抽選設定の読込障害時の画像API／予約未実行、ブログ画像の抽選除外を検証する。外れは`skipped_probability`として本文だけを保存する。モックのみで有料生成は行わない。

### Webホームの30件表示

`test_admin_workspace.cjs`で140コードポイントの展開、読み込み済み投稿内の検索、30件単位の末尾追加・既存行保持・取得バッファ再利用・スクロール監視の重複抑止と終了を検証。ブラウザでは3列／狭幅、近傍画像のタイルと取得失敗、日付・タグ検索、過去ページと最新への復帰を確認する。

### 30件追加読み込み・画像待機列（2026-11-20）

ホームとメンション履歴は初回30件、末尾の「過去の投稿を30件読み込む」で追加する。処理中はProgressView、失敗時は再読み込みを表示する。高速スクロールで自動取得が連鎖しないこと、連打時の重複取得防止、最終ページと検索・投稿者フィルターも確認する。画像待機列は8件を超えても後続を試行し、失敗分を残して成功分だけ削除する。実機性能と通信失敗を含む画像の確認は未実施。

### 音楽番組担当の最新情報検索

`test_workspace.py`でarchive.configuration.liveInformationSearchの担当だけWeb検索を必須化、日本時間の指定・公式ドメイン限定・出典の検査・検索OFF時の有料呼出抑止を確認。`test_music_tv_persona.py`で49→50人の原子的登録、再実行で既存保持、上限拒否、フォロー競合時のロールバックを確認。2026-11-20はbackend169件成功、本番Webで奏への質問と公式URL付き返信を確認。

## AWSプロフィール・@ID切替（2026-11-20）

`test_user_profiles.py`は同一@ID競合、変更・画像・改訂、別subject／scope拒否、最初の既存投稿保持、別プロフィールの投稿・会話・ジョブ取得不可、返信Workerの保存先、独立sequence、不変UUIDによる@ID変更／旧ID再利用後の投稿帰属を検証する。`test_admin_user_profiles.cjs`は名前の安全な描画、未登録ID・通信失敗時の選択保持、作成後再読込、画像保持・改訂指定・失敗時の入力保持を確認する。`UserProfileStorageTests`は実SQLiteで既存保存先の保持、別保存先で投稿が混ざらないこと、再オープン時の原投稿を確認する。

本番ではiPhoneの現プロフィールを初期登録してS3画像／SHA一致、Webで同じ表示名・@ID・画像、@IDによる同じプロフィールへの再選択を確認。別プロフィール作成・往復切替の本番実操作は未実施（隔離テストで分離確認）。Vesperaは最終版を上書き導入。初回のCLI起動は端末ロックで拒否されたが、その後の読み取りでAWSプロフィールの選択記録と名前・@ID・JPEG一致、DB整合性、既存523投稿の本文保持を確認した。iPhone内の投稿と写真を全件AWSへアップロードする機能ではない。

## コーヒー・AI情報担当と一覧ジャンル

`test_coffee_ai_personas.py`で50→55人の原子的追加、冪等性、上限、フォロー競合のrollback、検索・出典設定を検証。`test_persona_backup.py`で60人復元境界を検証。`test_public_feeds.py`でgzip配信と展開後サイズ上限、`test_admin_persona_genres.cjs`で複数ジャンル・未知人物・名前検索とジャンルの複合条件・全件復帰を確認。SwiftUIは指定Simulator向けbuildで検証する。目視／実機確認・本番配布は別途記録する。

### 週次重要ニュース

`python -m unittest discover -s CloudBackend/tests -p test_weekly_news.py -v`で週単位の重複拒否、3件の出典解決、候補の期間・host・期限・重複、日次上限、予算停止、解除競合、生成失敗、通常投稿／ブログからのlease先取り防止、日曜20時JSTの定義を検証。外部AIはモック。2026-11-21は最終11件、本番基準Workerの同11件と公開配信10件成功。配布成功と未来の定期実行成功を区別する。

### アニメ・VTuber担当の登録

`python -m unittest discover -s CloudBackend/tests -p 'test_*personas.py' -v`で従来6人の既定定義保持と新4人の安定UUID・日本語／公式情報の指示・広域検索・公開フィード除外・56→60人登録・編集／解除保持・競合rollbackを確認。`test_workspace.py`で検索必須・出典検査・検索OFF時の呼出抑止を回帰する。2026-11-21は6件＋11件成功、本番GetItem再取得と管理画面の新4人表示を確認。実生成と端末同期は別途確認する。

## 得意ジャンルからAIを探す

`/opt/homebrew/bin/node --test CloudBackend/tests/*.cjs`で自動分類（複数分類、未知人物、Mrs. GREEN APPLEの技術系誤分類除外、アニメ・VTuber・ゲーム）、ジャンルと検索の複合条件、ホーム右側の名前からのプロフィール表示、タイムラインに未表示のAIのジャンル検索、タグ選択解除を確認する。iPhoneは指定Simulator向けbuildでSwiftUIの整合性を検証する。画面確認時はAI一覧のPicker・横スクロールタグ・名前／ジャンル検索の組合せ、VoiceOverの選択状態を確認する。


## ニュース画像のURL参照

`python -m unittest discover -s CloudBackend/tests -p test_news_images.py -v`で、ニュース担当の画像設定ON／ブログheader指定でもOpenAI・画像予算・S3を一度も呼ばないこと、RSS画像の抽出、記事メタ情報、CDN／相対URL、容量上限・取得失敗、参照付き投稿の本文・出典保存とPOST_MEDIA未作成を確認する。

`node --test CloudBackend/tests/test_admin_workspace.cjs CloudBackend/tests/test_admin_posts.cjs`で、参照画像の優先、画像失敗時の枠除去、画像なし時のS3画像非取得を検証する。`swift test --filter 'ArticleImageURLTests|NewsArticleReferenceTests|CloudPostTests|NewsPublicationLimitTests|ThoughtMediaTests|AIPostDraftTests'`でメタ情報解析・危険URL拒否、画像なしでも本文と出典snapshotを保存すること、既存保存・重複上限を検証する。SwiftUI側は指定Simulator向けbuildで型検査し、実画像の端末表示は別途目視確認する。

## 自動投稿の事前見送り

`test_generation_preflight.py`で確認日時だけの変化、資料／記事hash／設定変更、初回、6時間／24時間／30分の境界、時計の逆行、創作の成功後の非休止を検証する。`test_backend.py`の`test_preflight_skips_before_all_paid_calls_and_new_source_unlocks`ではJOBSのAPI未呼出し記録、見送りによる期限非延長、検索／本文／画像／transport未呼出し、記事更新による解除を確認する。

## Webの画面URL・戻る位置

`test_admin_workspace_modes.cjs`でメニューとURLの対応、直接プロフィール、戻る／進む、履歴を増やさない復元、再読み込み相当の位置保持、不正URLのホーム復帰、連続移動を検証する。`test_admin_workspace.cjs`で読み込み済み行の保持と、描画の高さ変動後の投稿基準位置の補正を確認する。本番ブラウザではホームをスクロール→表示中の投稿者プロフィール→戻るで、同じ投稿のviewport位置を比較し、進む・プロフィール再読み込み・AI一覧往復も確認する。認証済みtokenや個人投稿全体を試験ログへ保存しない。

## WebのAI一覧の閲覧・フォロー

`test_admin_persona_cards.cjs`はカード全体をbuttonにせず名前・画像をプロフィールへ、設定ボタンを編集へ分離したことを検証。`test_admin_persona_genres.cjs`は名前・ジャンル・フォロー中の複合絞り込み、`test_admin_workspace.cjs`は一覧用フォロー操作の確認済み状態共有・表示更新・通信失敗時保持を確認。本番では設定・フォローの値を変更せず、名前／画像のプロフィール遷移、戻る時の絞り込み保持、編集画面の開閉、フォロー中だけ表示を検証する。

## iPhoneのAI一覧の直接プロフィール導線

AI機能→AIを見るから一覧を開き、折りたたみなしで名前・アイコンからプロフィールへ移動できること、戻った一覧にフォロー状態と操作ボタンが表示されることを確認する。プロフィールへのNavigationLinkとフォローbuttonが独立していること、長い名前・大きい文字でもボタンへ到達できることを確認する。ジャンルPicker・タグ・名前検索の既存挙動は維持する。コンパイル検証だけなら指定実機向けbuildを使い、XCTestを実行しない。

## iPhoneのフォロー中・名前・ジャンルの複合検索

AI一覧で全件→フォロー中のみ→名前検索＋得意ジャンル→条件解除を確認する。未取得の画面外AIが取得完了後に結果へ入ること、確認中表示、失敗時の確認済み結果と再取得、ログアウト時の案内、一覧内フォロー解除後の除外も確認する。実機試験では既存フォローを不要に変更しない。取得は350ms間隔で既存APIの毎秒5件枠に余裕を残し、429時は1秒待機して最大2回再試行する。今回の実機確認は状態変更なしで全62→55人、名前「AI」＋VTuber＋フォロー中で1人、全62人への復帰を確認。

## Web参照資料のフォルダ表示・ニュース件数

`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin_documents.cjs CloudBackend/tests/test_admin_public_feeds.cjs`で、入れ子フォルダの配下件数・直下資料の保持・初期折りたたみ、許可AI名検索時の一致数と自動展開、検索解除・該当なし、ニュース見出しと全体の記事数を確認する。ブラウザではフォルダの開閉、検索解除時の開閉状態の復帰、狭幅・長いパス、既存の参照設定・削除操作への到達を確認する。表示上の階層であり、資料の移動や同期元の構成変更は行わない。

## Webのフォローチェックと表示情報キャッシュ

`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin*.cjs`で検証する。`test_admin_workspace.cjs`はチェックの即時反映・重複操作抑止・保存失敗時の復帰・古い一覧応答との競合・未確認状態の操作禁止を確認する。`test_admin_persona_cache.cjs`は再読み込み時の基本情報再利用、フォロー／設定情報の保存対象外、所有者分離、ログアウト後の遅延書込抑止、破損・期限・容量制限・保存拒否、15分間隔の更新と非表示中の抑止を検証する。`test_admin_persona_icons.cjs`は永続画像のSHA検証・通信省略・破損画像の取り直しを確認する。ブラウザでのレイアウト・キーボード操作・本番配布は別途確認する。

## AI一覧の検索条件保持

`test_admin_persona_filters.cjs`で3条件の保存・新規画面への復元・一括解除・破損値／型違い・保存不可・削除済みジャンルを検証。`test_admin_workspace_modes.cjs`で上部ナビの配置と設定サブメニューを検査する。ブラウザでは3条件を設定→別画面→再読み込み→同じ条件と結果→解除を確認。iPhoneは3条件を設定→通常再起動→AI一覧を開く→3条件を確認→解除を実施する。保存先はWebの同じブラウザとiPhone内のUserDefaultsで、端末間同期ではない。

## Web上部タブの固定

ホーム・AI一覧をスクロールし、共通メニューがviewport上端に残ること、タブ切替と設定・運用ドロップダウンが操作できることを確認する。ホームの左右の追従領域がタブの下に収まることも確認する。CSSだけの変更では既存ナビテストと本番ブラウザの位置・操作確認を使う。

## iPhoneのプロフィール編集・切り替え導線

ホーム左上の本人アイコンとプロフィールの「プロフィールを切り替える」から専用ページを開く。現在のプロフィールのチェック、別行のタップで切り替え、一覧取得失敗時の再試行、同期・生成中の切り替え失敗表示を確認する。プロフィールの「プロフィールを編集」では表示名・@ID・写真の保存、失敗時の入力保持、キャンセル時の変更破棄を確認する。実アカウントの作成・切り替えで投稿領域が変わるため、隔離したデータで行う。2026-11-22は指定Simulator向けbuildのみ成功、画面操作・実保存は未確認。

## Web版のプロフィール編集・切り替え導線

`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin_user_profiles.cjs`で編集／切り替えの別画面、閉じて再表示した入力、現在の選択表示、UUIDによる直接切り替え、失敗時の選択保持・再試行を確認する。既存の保存改訂・画像保持・通信失敗時入力保持テストも維持。画面確認はホーム左側／本人プロフィールから両画面を開き、AIプロフィールに本人用操作が出ないこと、閉じる／Escの復帰、狭幅の表示、長い名前を確認する。2026-11-22のWebテスト全81件成功。ブラウザ目視・実保存・本番配布は未実施。

## Web UIの操作制御・未保存確認・取り込み前確認

`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin_*.cjs`で回帰する。`test_admin_ui_safety.cjs`は対象フォームのみ停止・重複実行抑止・元のdisabled保持・未保存の取消／破棄・保存中の終了抑止・古い通知の抑止・選択時のPUTなし・同名更新revision・部分失敗の未完了のみ同一ID再試行・保存後の再読込失敗・無効ファイルを確認。`test_admin_workspace_modes.cjs`は画面移動取消時のURL保持とブラウザバックの保護、`test_admin_public_feeds.cjs`は検索と失敗／期限切れ絞り込みの複合条件を確認する。

ブラウザは本番から切り離したfixtureで検証できる。82資料のフォルダと詳細、AI編集の閉じる／Esc／保存、取り込みファイル選択→新規／更新確認→実行、待機中に他の画面操作が停止しないこと、コピー／閲覧結果の近傍表示を確認する。320／390px・200%拡大・長いパス／閲覧数・キーボード／読み上げは別条件として扱い、実施した条件だけを記録する。ファイル選択拡張の権限不足は設定を変更せずネイティブ選択で代替できる。実AWSの資料や人物設定を検証目的で書き換えない。

## 上部タブからホームへの読書位置復元

`test_admin_workspace_modes.cjs`でホーム→AI／費用→ホームの位置・読み込み件数・検索状態、履歴の戻る／進む、プロフィール位置との区別、保存されたホーム状態からの再開を確認する。`test_admin_workspace.cjs`の`route restore`で投稿基準位置の補正を検証。本番では追加読み込み済みのホームから上部タブを直接クリックして往復し、同じ投稿のviewport座標と件数を比較する。ブラウザ自動操作のlocator.clickは操作前に画面をスクロールさせる場合があるため、固定タブの座標を確認した直接クリックで比較する。

## AI一覧・参照資料のタブ再訪位置

`test_admin_workspace_modes.cjs`でホーム／AI一覧／参照資料の位置分離、初回先頭、ブラウザの戻る／進む、プロフィールでAI一覧の位置を上書きしないこと、中間画面の再読み込み後の保存状態利用を検証する。本番ではAI一覧と参照資料をそれぞれスクロールし、固定タブを座標で直接クリックして往復。scrollYと表示中要素のviewport位置を比較する。参照資料の内容・AI設定・フォローを検証目的で変更しない。

2026-11-22本番反映: Chromeでホーム／本人プロフィールから編集・切り替え画面を開き、仮入力→閉じる→再表示で元の値、Escで閉じる、登録済み2プロフィールの往復切り替え、元選択への復帰を確認。プロフィール内容の実保存・新規作成は行わない。ローカル全83件成功。最新本番へ最小差分を組み込んだ配布候補は対象32件成功。未配布のフォローチェック／キャッシュ向け3件は変更前本番でも同じ失敗となることを照合し、候補の検証対象から除外。配布3ファイルのCDN SHA一致・invalidation Completed。

## WebのAIレター・AIブログ

`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin*.cjs CloudBackend/web-reading/reading.test.cjs`で既存ナビ・投稿等と、新規React画面のページ再試行・保存HTMLの無害化・既読・ログアウト後の遅延応答破棄を確認する。新規画面のテスト依存は`CloudBackend/web-reading/`で`npm ci`して用意する。

`/private/tmp/secondbrain-cloud-venv/bin/python -m unittest discover -s CloudBackend/tests -p test_letters.py -v`で所有者／scope、入力検証、再送・本文不一致拒否、既読の単調性、20件ページ境界、記事のapp／admin取得共用を確認する。iPhoneの同期は指定Simulator向けbuildで型検査し、実機の既存レター送信・Web既読の再取得は別途確認する。架空レターを本番へ作らない。

## Webダイアログの背景クリック・編集保護

`node --test CloudBackend/tests/test_admin_dialog_dismiss.cjs CloudBackend/tests/test_admin_user_profiles.cjs CloudBackend/tests/test_admin_ui_safety.cjs`で背景クリック、内容領域・ドラッグ・pointercancelでの終了抑止、編集破棄の取消／確定、保存中の終了防止、失敗時の入力保持と成功後の基準更新を確認する。ブラウザでは閲覧2画面、AI編集／新規、プロフィール編集／切り替えを開き背景で閉じる。編集値は保存せず、破棄確認のキャンセル後に保持されることを確認する。保存待ち・失敗は隔離テストで再現し、本番のデータを試験のため書き換えない。

## AIプロフィールのヘッダー画像

`node --test CloudBackend/tests/test_admin_persona_headers.cjs`で20個の一意ID・同梱SVGの存在、不正IDからのURL生成拒否、保存済み選択の表示、画像選択とプレビュー、標準背景への解除、新規AIへの入力持越し防止を確認する。`test_persona_headers.py`で管理PUT→app GET、省略更新での保持、改訂競合による上書き拒否、解除、不正値の書込拒否、全20種のバックアップ形式を検証する。既存の`test_persona_backup.py`と`test_backend.py`も回帰する。

iPhoneは指定Simulatorへのbuildで型検査。画面確認ではWebの設定を開く→画像を選ぶ→保存→プロフィール→再読み込みと、標準背景への解除、失敗時の入力保持、狭幅とキーボード選択を確認する。iPhoneでは同じAIを開き直し、画像表示と設定取得失敗時の再試行を確認する。2026-11-22は自動検証・buildのみ成功、画面目視・実保存・本番配布は未実施。

## 設定・運用の画面別スクロール位置

`test_admin_workspace_modes.cjs`の`each settings destination`で稼働状況・費用・投稿管理・履歴・システム構成の位置が独立し、別タブとの往復とブラウザの戻る／進むでも保持されることを確認する。本番では固定タブを直接クリックし、各画面で同じscrollYへ戻ることを比較する。設定の保存・自動実行の起動・費用取得の実操作を試験目的で実施しない。

## Webの同梱アイコン

`python3 -m unittest discover -s CloudBackend/tests -p 'test_web_icons.py' -v`でsymbol69個とuse参照、装飾のaria-hidden、公式AWS素材、ライセンス、再生成の冪等性、外部参照・実行可能SVGの拒否を確認。`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin_icons.cjs`で動的ボタンのラベル保持・重複なし・既存アバター除外・記号置換を確認する。ブラウザは構成図の実描画、投稿操作列の文字・閲覧数、390px相当の幅と固定タブ、読み上げ用名称を確認する。CSSの旧action-iconがある場合は二重表示しないことも確認する。

## Web操作の一括検証待ち（2026-11-22）

ユーザー指示により追加修正後のテストは後日まとめて行う。対象と期待結果は`QUALITY_BACKLOG.md`のWEB-UI-08〜11および「Web全体の一括検証キュー」を参照。修正前の既存96件の成功・本番画面の確認と、追加実装の未検証を区別する。読書画面は配信bundleのビルドのみ実施済み。

## 投稿を中心にしたWebデザインの回帰

`cd CloudBackend/web-reading && npm run build`で既存Reactの配布物を生成し、Git rootから`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin_*.cjs CloudBackend/web-reading/reading.test.cjs`を実行する。投稿入力の入口が送信を起こさないこと、閉じた下書きの保持、認証終了時の本文・会話消去、意味のあるラベルを保ったいいね／保存、投稿後から届いたAI情報の反映を確認する。既存の再送ID・空入力・上限・API失敗・記事遷移も回帰する。

正規ログインの実データを使い、1440px／390px／320pxで本文16px、全幅のモバイル本文、投稿ダイアログ、AI検索、資料のフォルダと詳細、運用フォーム、表の内部スクロール、タブ現在位置・戻る／進む、focusを確認する。`scrollWidth`だけで完了とせず、実際の投稿入力と下書き再表示まで確認する。実送信・課金生成・設定変更は閲覧検証と区別し、スクリーンショットをGitへ保存しない。設計基準は`CloudBackend/WEB_DESIGN.md`。

## Learnleaf学習Web

`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin*.cjs CloudBackend/web-reading/reading.test.cjs CloudBackend/web-learning/learning.test.cjs`で既存Webと学習を回帰。架空契約fixture、LF正規化hash、危険リンク、HTTP状態、GETのみの認証再試行、PUT結果不明時の再取得、解除／コレクション削除／UUID衝突／読書位置、記録UIとrevision、ログアウト後の遅延結果破棄、学習URLの履歴を確認する。build・ローカルpreviewと本番の別途受入は`CloudBackend/web-learning/README.md`を参照する。

## Web操作修正の回帰（2026-11-22・実施）

`node --test CloudBackend/tests/test_admin*.cjs CloudBackend/web-reading/reading.test.cjs`で今回のWeb回帰115件成功。`test_admin_operation_integration.cjs`は実HTMLとJSをJSDOMで組み合わせ、資料からのAI編集・未保存／処理中の終了防止・元のdisabled保持・初回取得失敗時の再試行・任意操作要素のない画面での初期化を確認する。JSDOMは既存`CloudBackend/web-reading/node_modules/jsdom`を利用する。本番候補は対象43件成功（未配布のLearnleaf学習テストは対象外）、後続の本番app.jsも主要処理一致と統合8件成功。本番Chromeの詳細履歴／再読み込み・現行8画面・CSS幅390px・編集破棄取消を確認。標準beforeunloadの実手動、Safari、拡大・読み上げ等は課題表の継続条件を参照。

## YouTube新着の選別（2026-11-22）

`test_youtube_discovery.py`で24時間ちょうど／期限外・未来・日時不明・再生数不明、包含／除外語、順位、部分取得失敗、投稿済み除外、旧PUTとbackup保持、容量境界、本文／画像AIを呼ばない投稿と手動会話、候補なしの見送りを検証する。`test_admin_youtube.cjs`は実フォームの再表示・0再生の保持・空除外語・未保存保護・PUT payloadを確認する。ペルソナ上限テストは`domain.MAX_PERSONAS`を参照する。

本番確認では、公式サイトのリンクと公開フィードの発信者名を照合する。最新のフィードに24時間以内の動画がない場合も正しい結果として扱い、日時・再生数を作らない。検証目的だけの投稿や有料生成は実行しない。iPhoneの人物・アイコン・投稿は通常同期での確認が別途必要。

YouTube担当のiPhone確認では、「資料・外部情報」で取得方式、公開後時間、最低再生数、包含／除外語と対象チャンネルを確認する。従来担当はWeb検索を表示し、新フィールドがない旧JSONも読めること、読込失敗時の再試行で設定を再取得できることを確認する。iPhoneから設定を書き換える導線は追加しない。2026-11-22に指定Simulator向けbuild・本番3担当／旧JSONのSwift decodeを確認済み。実機の表示・同期は未確認。

学習Webの補完検証は、表・複数行コード・リスト・相対リンク・曖昧タイトル拒否・スクロール位置のSwift epoch保存・CAS結果不明の反映済み／未反映を追加。2026-11-22の最終Web131件・設定/IaC2件成功。Chromeローカルfixtureで本文→読了→保存→離脱確認→一覧の読了表示を確認。本番接続・実機受入とは区別する。

## Web統計の全体件数

`test_admin_posts.cjs`で全cursorの取得・ID重複排除・IDのない設定変更記録の保持・途中失敗とcursor循環時の旧集計保持を確認。`test_admin_history.cjs`・`test_admin_usage.cjs`も実行する。本番では投稿が50件で止まらず全件へ到達すること、AI別の投稿件数と概算費用が初期折りたたみで、開閉・AI選択後も投稿合計が変わらないことを確認。実行記録は保持期間90日の保存済み全件。全ページ取得中や取得失敗を0件と表示しない。

### 学習Webの本番段階検証（2026-11-22）

`web-learning/learning.test.cjs`に任意配列null、記録専用ページ、履歴、読了／お気に入りの解除、コレクション作成／所属／削除、無関係・過去記録保持、可視・フォーカス計測、二重保存、運用bootstrapとの独立を追加。最終本番候補の69件成功。fixtureの390／1440 CSS pxで横はみ出し0、記録保存・記録ページ・Tab操作を確認。本番はstateWrite=false。新scope付きの本人認証、実記録の明示保存、プロフィール切替と本番回帰は認証後に受け入れる。iPhone実往復と有料生成は未実施。詳しい成功／未確認の区別は当日の配布sessionを参照。

## WebとiPhoneのUI・人物表示の共通確認

`test_admin_page_contract.cjs`はナビ先の画面枠と初期化する設定要素の欠落／重複を確認。`test_admin_persona_display.cjs`は管理統計の完了を待たない人物先行表示とログアウト後の破棄、`test_admin_persona_icons.cjs`は非表示／除去済み画像が現在の表示を待たせないこと、`test_admin_api_retry.cjs`は共有取得枠・GETだけの再試行を確認する。統計の見出しテストは装飾SVGを除いて日本語ラベルを照合する。

実画面では320px幅のAI一覧1列・14pxタブ・横はみ出しなし、画像取得成功と検索再読込を確認する。iPhoneは検索欄常設、名前→プロフィールと独立フォロー、設定の文字位置、ブログ／レターの画像・文字・余白を確認。検証のため実フォローや生成設定を変更しない。

2026-11-22の本人OAuth受入で、学習catalog425件・YAMLのhash照合済み本文・既存読了／お気に入り／時間集計、プロフィール切替後の記録不変・元への復帰、検索語復元、ブログ／レター一覧と投稿入力dialogを確認。configの保存UI有効化後も全state・revision21・291区間不変。一時的なFailed to fetchは手動再試行で復帰。実保存の試験PUTとiPhone実往復は未実施。検証証跡は`sessions/2026-11-22-learning-oauth-acceptance.md`。

## 美術系アカウント（2026-11-22）

`test_art_personas.py`で3担当の役割、公式検索ドメイン、現在の展示／所蔵の区別、画像生成OFF、検索必須、65→68人の追加・冪等性、人数超過・フォロー競合の全体取り消し、登録factoryとアイコン数不一致のAWS接続前拒否を確認する。`test_workspace.py`は美術会話に音楽番組専用指示が混ざらず、公式美術館の引用URLを確認して回答すること、従来の音楽番組検索・出典なし拒否も確認する。

実運用では美術館公式ページの開催年・会期・東京の会場を照合し、所蔵作品の紹介を現在の展示と取り違えていないか確認する。本人指定の画家が見つからない場合、「確認した範囲では未確認」と「どこにも開催されていない」を区別する。登録や設定の成功と、実生成の内容評価・iPhone同期の画面確認は分けて記録する。

## 共通のブラウザ操作UI

`/opt/homebrew/bin/node --test CloudBackend/web-reading/browser-ui.test.cjs CloudBackend/tests/test_admin_workspace_modes.cjs CloudBackend/tests/test_admin_navigation.cjs`で通常／修飾キーリンク、下書きとDOMの保持、操作絞込とEnter、編集中／モーダル中の割込防止を確認。本番ではCmd/Ctrl+K・Escape、共通投稿、アカウント、9画面リンク、履歴、320pxのヘッダーを確認する。

### 学習Webの実OAuth・保存と取得耐性の受入

本人OAuthで425記事一覧・検索・YAML/BNF/RAGの実本文と記録を確認。全backupの退避後に本番で読了／お気に入りの有効・解除、読書位置、コレクション作成／所属解除／削除を明示保存し、元291区間・無関係progress・過去記録を前後比較した。プロフィール切替でも同じ本人記録を表示。通信のタブ共通間隔、別タブ429、遅いauth、限定retry、PUT非再送、署名本文GETのtoken非送信、UTF-8/hash、失敗時loading終了、遅いbootstrap後の未保存変更保持を追加回帰で確認する。最終実配布物のテスト結果は当日のproduction sessionを参照。本番ログアウトは他の並行認証利用を終了させないため未実施で、遅延応答／失効／更新は隔離テストと区別する。

## 画面別の検索・操作UI

`/opt/homebrew/bin/node --test CloudBackend/web-reading/screen-ui.test.cjs CloudBackend/tests/test_admin_documents.cjs CloudBackend/tests/test_admin_persona_cards.cjs CloudBackend/tests/test_admin_ui_safety.cjs`で検索結果への複合条件、再描画、解除、読み込み中の未確定0件抑止、必要ID保持、取り込み・編集保護を確認。正規ログインで1440pxと390pxのAI・学習・参照資料・設定を表示し、保存を伴わず検索・追加ダイアログ・項目ジャンプを確認する。

## AI検索・本文生成の診断と構造化出力

`/private/tmp/secondbrain-cloud-venv/bin/python -m unittest discover -s CloudBackend/tests -p 'test_ai_generation.py' -v`で検索／本文ごとの診断、出力上限到達時のusage保存、推論・キャッシュtoken数、HTTP／timeout／接続失敗の分類、JSON不正とshape不正、本文のURL／4000文字検査、予算精算失敗時の取得済usage保持、診断保存失敗が再生成を起こさないことを確認する。Motoの実DynamoDB API経由で同じjobIdの検索成功・本文失敗が別記録として取得できることも検証する。本文・入力・秘密値を診断へ保存しない。

`test_backend.py`・`test_monthly_budget.py`・`test_blog.py`・`test_weekly_news.py`・`test_workspace.py`・`test_ai_input_budget.py`で日次枠・共通lease・課金精算・構造化出力の見送り・出典検査を回帰する。本番確認は既存定期実行のJOBSと`AI_DIAGNOSTICS#<jobId>`のQueryを照合し、APIがスキーマを受理して検索／本文のtoken数が記録されたことを確認する。試験のための二重生成・故意の本番失敗は行わない。

## React共通操作の段階移行

`cd CloudBackend/web-reading && PATH=/opt/homebrew/bin:$PATH npm run build:browser`の後、Git rootで`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin*.cjs CloudBackend/web-reading/*.test.cjs CloudBackend/web-learning/learning.test.cjs`を実行する。2026-11-22は183件成功。Reactのstate更新を待って検証し、実routerとのCtrlリンク・移動取消・戻る履歴、既存DOM／listenerと未保存入力の保持、ログアウト直後の旧操作抑止・表示消去・再ログインを含む。

`node CloudBackend/web-reading/preview-browser.cjs`で127.0.0.1:8774へ確認用fixtureを配信する。実HTML／CSSと共通操作bundleを使い、認証・保存controllerだけを架空の動作へ置換する。外部接続とフォーム送信はCSPでも禁止する。操作検索→Enter→URL移動、投稿を閉じて開いた下書き、アカウント表示、390px幅の横はみ出しを確認する。実認証・API保存・本番画面の受入とは区別する。

## 詳細の読書・検索・返信UI

`/opt/homebrew/bin/node --test CloudBackend/tests/test_admin_workspace.cjs CloudBackend/tests/test_admin_posts.cjs CloudBackend/tests/test_admin_dialog_dismiss.cjs CloudBackend/web-reading/detail-ui.test.cjs`で下書き保護、プロフィール条件解除、DOMを書き換えない本文検索、固定バー回避、目次と記録への移動、詳細閉じるを確認。配布候補は`SECONDBRAIN_WORKSPACE_SCRIPT`で本番候補を指定し、未配布の別機能の期待値と区別する。本番ではPC1440px／モバイル390pxの実プロフィール・記事本文・投稿詳細で検索と返信入力まで確認し、試験投稿や学習記録PUTは行わない。


## Web編集フォームの下書き保持（2026-11-22）

`/opt/homebrew/bin/node --test --test-timeout=10000 CloudBackend/tests/test_admin*.cjs`で管理Web139件成功。`test_admin_editor_drafts.cjs`は既存／新規AIの独立した下書き、編集開始revision、一覧にない選択資料の復元を検証する。`test_admin_ui_safety.cjs`は無効な選び直しでの既存取り込み選択の保持も検証する。プロフィール、統合、YouTubeのclose／Escapeは「入力を保持して閉じる」に合わせた。以前の破棄確認の記述はこの変更前の履歴。

配布候補の安全性・下書き・プロフィールは`SECONDBRAIN_TEST_ADMIN_DIR`にapp.js／user-profiles.jsの置き場所を指定して、ローカル未配布差分を混ぜずに確認できる。ログイン後の実データを1440px／390pxで開き、仮入力→閉じる→再開、資料選択→無効な選び直し→選択保持を確認する。本番の試験保存は行わず、仮入力を元に戻す。下書きはタブ内メモリで、永続保存ではなく離脱確認を設ける。

## Web主要画面のReact移行（2026-11-22・本番反映）

`CloudBackend/web-reading/`で`npm run build:views`と`npm run build:browser`。Git rootから`node --test --test-force-exit CloudBackend/tests/test_admin*.cjs CloudBackend/web-reading/*.test.cjs CloudBackend/web-learning/learning.test.cjs`を実行し最終194件成功。--test-force-exitは全テスト終了後のタイマーを残さないために指定した。途中で並行作業の下書き保持仕様と旧テストに不一致があったが、最新のテストへ揃えた最終結果は全件成功。

`SECONDBRAIN_ADMIN_DIR=/absolute/path/to/candidate node --test --test-force-exit CloudBackend/web-reading/views.test.cjs`は最新本番HTML／controllerを基準とした候補で8件成功。全IDと非制御フォーム初期値／reset、編集入力、参照資料の階層・開閉・許可、checkbox、投稿keyと展開の保持、終了時のroot破棄、安全な文字列／コピー失敗／空表と料金未計算／復元差分を確認する。

本番ChromeでAI68人・資料83件・学習425記事・ブログ4件／レター1件、AIプロフィール往復・下書きを閉じて再編集・統計、1440／390CSS pxの横はみ出し0とerrorログ0を確認。入力した検証文字列は元へ戻し、実保存・フォロー実変更・有料生成・本番ログアウトは実行していない。復旧・ビルド境界はweb-reading/README.mdを参照。


## AIごとの記事画像選別

`PYTHONPATH=CloudBackend/src /private/tmp/secondbrain-cloud-venv/bin/python -m unittest discover -s CloudBackend/tests -p test_news_images.py -v`で広告領域・ロゴ・小画像除外、画像と本文・個別指示のAPI入力、図表／美術の既定、原則1枚・2枚目の理由必須・上限／候補外拒否、旧RSS画像の無条件採用停止、取得／判定失敗・取得OFF、Workerの設定接続を確認する。`test_backend.py`は既存APIの設定保持、`test_persona_backup.py`は新設定のbackup形式、`test_ai_generation.py`はimage_selection診断・既存予算経路、`test_weekly_news.py`と`test_art_personas.py`は既存生成／人物設定を回帰する。単体実行でdomainのimportが必要なものは同じPYTHONPATHを指定する。

`node --test CloudBackend/tests/test_admin_youtube.cjs CloudBackend/web-reading/views.test.cjs`で専用欄の既定・下書き保持・AI間の分離・PUT payload、Reactフォーム契約を確認する。HTML変更後は`node CloudBackend/web-reading/build-views.cjs`を実行する。2026-11-23はPython121件・Web11件とbuild成功。本番の実画像品質・有料API呼出・iPhone表示は未確認。画像の意味判定はAIによるため、実運用で作品名・作者・記事との一致と広告混入を別途確認する。

## Web画像キャッシュ（2026-11-23）

`node --test CloudBackend/tests/test_admin_persona_cache.cjs CloudBackend/tests/test_admin_persona_icons.cjs`で、利用者分離・再読込・同時取得共通化・SHA不一致拒否・保存拒否・ログアウト後の遅延保存防止を検証する。Cache StorageのfixtureでlocalStorage保存拒否時も68人の画像を再取得せず読み込み、128件上限と消去を確認。Web全回帰は198件成功。本番候補の投稿・workspace・cache・readingを組み合わせた検証も実施。

本番ChromeではResource Timingでブログ画像APIが初回5件→再読込0件、5枚のdecode済み表示、ホームのアイコンAPI0件を確認。静的SVGは`public, max-age=86400`で初回転送2522B→2回目0B。公開26件のSHA・Cache-ControlとCloudFront Completedを照合。ログアウトの実操作は行わず隔離テストで消去を検証。記録は`CloudBackend/.local/image-cache-release/browser-verification.json`と`verified.json`。

2026-11-23本番配布候補: 最新本番ZIPへ今回差分だけを適用して、API設定保持／backup10件、Worker画像／週次／診断／月次予算42件成功。Web最新版への再統合後、実HTML／app.js／views.jsと既存workspace.jsの11件成功。React本番旧HTMLを再buildした結果が本番views.jsと完全一致することを先に確認し、別のReact変更を混ぜていない。Worker用テストはfixtureの管理API操作を分離してDynamoDBの架空人物設定を使う。本番ブラウザでAI68人と美術担当の設定欄・作品画像選択を確認。実際の画像判定APIの品質・iPhone表示は未確認。

## 静的画像URLの自動更新

`python3 -m unittest discover -s CloudBackend/tests -p test_static_assets.py -v`で、内容変更時だけURL更新・未変更画像のURL保持・旧URLの画像保持・HTML／CSS／JSと動的カタログの参照整合・外部URLの保持・キャッシュ設定・入力出力フォルダの重複拒否を確認する。AWSも画像生成APIも呼ばない。`node --test CloudBackend/tests/test_admin_persona_headers.cjs CloudBackend/tests/test_admin_user_profiles.cjs`で表示・選択・下書きの既存動作も確認する。


### 公式記事host・作品図版の実確認

`ImageSelectionTests.test_only_www_alias_is_allowed_for_configured_article_domain`でwww有無だけを許可し、任意subdomain・偽装suffix・IP・HTTPを拒否する。`test_met_collection_api_resolves_exact_public_domain_work`で作品ID一致、公開図版、公式画像host、許可外記事hostの取得前拒否を確認する。本番候補は画像関連3classの14件成功。別作業の`NewsGenerationHardStopTests`を含む15件では既存本番と同じeditorial画像生成の1件が失敗し、変更前の本番ZIPでも再現。今回の取得漏れ修正には混ぜていない。

2026-11-23: 実API6呼出し中5件HTTP200、1件は画像取得のHTTP400。最終の本番ZIP再取得後はニュース・絵画2件ともHTTP200、関係するグラフ／フェルメール作品を各1枚採用し、無関係な商品画像／別作品は除外。Chromeで作品画像555×624の読込と実作品を目視確認。画家と展覧会ノートの直近例は作品図版なし・取得制限が残り、成功に含めない。検証投稿の公開なし。詳細は当日のquality sessionを参照。

## ミオ管理補助とAI整理

`PYTHONPATH=CloudBackend/src:CloudBackend/tests:CloudBackend/scripts /private/tmp/secondbrain-cloud-venv/bin/python -m unittest test_mio_agent test_persona_reorganization test_youtube_discovery test_news_images test_workspace test_weekly_news -q`で、固定ID以外のツール拒否、資料許可リスト、引数検査、3応答の上限、関数結果を返して1返信だけ保存する往復、他担当を残す優先巡回、削除と件数の改訂条件、統合元の欠落拒否、ニュースと画像OFFのブログ生成停止を確認する。YouTubeは70チャンネルのキャッシュ参照、少数再生の新人候補、推薦動画のchannelIdを本人と誤認しないことを確認。`node --test CloudBackend/tests/test_admin_youtube.cjs`は探索方式の表示と編集保存の保持を確認。これらは実OpenAI・検証投稿・本番キャッシュへの試験書込を行わない。

## 削除済みAIの投稿抹消

`PYTHONPATH=CloudBackend/src:CloudBackend/tests /private/tmp/secondbrain-cloud-venv/bin/python -m unittest test_letters test_persona_content_erasure -q`で対象と保持人物の重複拒否、本人の保護、プロフィール別複製の選別、共有画像・prefixの検査、未解決の最終発言での停止、消去markerの通常拒否と保存競合時の正本／一覧rollbackを確認する。本番では本文を退避せず所有者ID・キーだけを調べ、削除後に対象残存0と保持側不変を再取得する。

## SQLite本体とバックアップの指定AI消去

`python3 -m unittest discover -s CloudBackend/tests -p test_sqlite_persona_erasure.py -v`で対象だけの消去、保持本文・写真・他人の返信、レター、外部キー整合性と本人拒否を確認する。実機反映はDBを開く前に元DB／WALと候補のSHAを照合し、正常起動後は新しい投稿の追加を認めたうえで、元の保持投稿・投稿者・写真・レターが内容不変で残ることを再取得で確認する。全DBを初期化したり、正常同期で追加された投稿を古いファイルSHAへ戻したりしない。

### 8人の日次投稿とミオの監視

`PYTHONPATH=CloudBackend/src:CloudBackend/tests python -m unittest test_persona_monitoring.MonitoringTests test_mio_agent test_public_feeds test_regional_feeds test_generation_preflight test_backend.BackendTests -q`をMotoとmockで実行する。JST日付境界、同日の旧成功、空本文の非消費、原子的な日次枠／緊急hash、公式host／担当地域／鮮度／訓練除外、夜間と全体停止、30分の再試行待ち、10分内の重複確認禁止、所有者admin認証、ミオ専用の限定確認依頼、対象配信だけの取得と10分間隔の維持を検証する。配布候補を先にimportして最新本番との差分も同じテストで確認する。実OpenAI APIや架空の本番投稿は使わない。

### 公式告知とiPhoneのミオ管理確認

`test_official_watch.py`と`test_persona_monitoring.MonitoringTests`でHTMLの構造・日付・許可host、初回基準、同じ内容の再検知防止、発表日の精度、商品分野別の単独担当、所有者app認証、Mio固定ID、現在の人数の明示、再確認以外の変更拒否を検証する。`test_mio_agent.py`は生成前の最新状態の取得と限定ツールも確認する。Swiftは`swift test --filter 'mioManagement|pilot|AIReply|AIPostDraft'`で、直接の再確認依頼と引用／否定の除外、Mioだけへの状態添付、未取得時に人数を補わない指示、実際の返信／生成用promptへの接続を確認する。iPhoneの実API利用は所有者の既存ログインで行い、確認用の有料生成は行わない。

## 毎時の天気bot

`PYTHONPATH=CloudBackend/src:CloudBackend/tests:CloudBackend/scripts /private/tmp/secondbrain-cloud-venv/bin/python -m unittest test_weather_bot -q`で気象庁の時刻／品質フラグ・欠測・予報期間・次時間帯の明示・体感温度・生成数値の拒否・毎時の排他・夜間継続・フォロー・上限・取得失敗を確認する。`test_persona_backup`でbot役割の往復、Webの`test_admin_persona_genres.cjs`でジャンルを回帰する。実気象庁読取と本番の自然な毎時投稿は別に確認し、架空の気象データを本番へ投稿しない。

## 本・宇宙APIの生成接続

`python -m unittest discover -s CloudBackend/tests -p 'test_knowledge_apis.py' -v`で、年替わりの検索範囲、古い／未来／著者なし／不正IDの本の除外、NASAの日付・出典host、キャッシュ失敗時の参照除外、API根拠なしの有料生成抑止、事実と背景知識の指示がOpenAI入力・投稿の参照保存まで届くことを確認する。外部APIとOpenAIの実通信・実文の品質はモック検証と区別する。

## 文化・新刊・音楽・研究API

`/private/tmp/secondbrain-cloud-venv/bin/python -m unittest discover -s CloudBackend/tests -p test_knowledge_discovery.py -q`。新刊183日・月精度と和式出版年月・不正URL／XML・論文の要旨／撤回・担当分離・紹介済みURL・取得失敗時のAI非呼出し・キャッシュからOpenAI生成と出典保存をモックで確認する。配布時は最新API／Worker ZIPの候補から各moduleを先にimportし、同テストと公開取得／日次上限の回帰を実行する。

### 分野別指示とミオの毎時分析報告

`PYTHONPATH=CloudBackend/src:CloudBackend/tests python -m unittest test_domain_workflow test_mio_agent test_persona_monitoring.MonitoringTests test_backend.BackendTests test_public_feeds test_regional_feeds test_official_watch test_generation_preflight -q`をMotoで実行する。指示の再送・改訂競合・取消・期限・中断、投稿との原子的結果返却、根拠ID、フォロー解除、正常見送りと要相談、速報担当予約、並行追加人物の保持・移行の全件rollback、毎時1報告・夜間・日次200・失敗時の分析未完了表示、所有者app認証とプロフィール別RPC結果を確認する。

配布候補を先にimportして同じ検証を行う。既存本番でも失敗するテストは原本で再現して区別し、新しい失敗を除外しない。Swift関連テストと既存実機へのbuildを行う。実OpenAI利用は本人承認済みであり、実データによる本来の毎時報告と分析結果の保存を確認する。架空の本番指示・確認用の偽投稿は作らない。

### 出力上限時の2倍・1回再試行（2026-11-23）

`test_ai_generation.py`で、初回上限と2回目上限・成功／再失敗、同一requestId・試行番号、入力payload不変、各回の予算経由、再試行前の予算停止、通信・解析・診断保存・精算障害での再送防止を確認する。Motoで検索と本文2試行の3診断が取得できることも確認する。

## 自動投稿Workerの停止位置ログ

`PYTHONPATH=CloudBackend/src:CloudBackend/tests:CloudBackend/scripts /private/tmp/secondbrain-cloud-venv/bin/python -m unittest test_worker_observability test_domain_workflow -q`で、早期見送りを含む実行開始／完了、例外再送出、ログ出力障害時の結果保持、AWSエラーコード・transaction内の操作番号／partition識別、本文・入力・秘密値・例外message・CancellationReasonsのItem非出力を確認する。配布候補は最新本番ZIPへ今回の3ファイルの差分だけを適用し、候補moduleを先にimportして検証する。並行作業で追加された未配布テストと本番コードの差は本番基準でも再現するか確認する。

Workerの管理レコード削除権限は`test_backend.InfrastructureTests.test_worker_cleanup_permission_is_limited_to_coordination_records`で、対象Table限定・DeleteItemのみ・DOMAIN_REPORT_PENDING／DOMAIN_ACTIVE#*／DOMAIN_TOPIC_OWNERだけであることを検証する。POSTS／DOCUMENTS／PERSONAS／SYSTEM／DOMAIN_TASKS#分野／DOMAIN_REPORTSなどの削除は許可しない。実運用では報告のAI診断成功だけで復旧とせず、report_commitの成功、JOBSと現存POSTSの対応、処理済みpendingの消去、後続通常枠の担当処理を確認する。

## 公開資料の探索API（2026-11-23）

`PYTHONPATH=CloudBackend/src:CloudBackend/tests /private/tmp/secondbrain-cloud-venv/bin/python -m unittest test_source_exploration test_domain_workflow test_mio_agent test_monthly_budget -q`で公開検索語・CQL escaping・固定host・二次資料表示・出版日時非捏造・不正XML／DOI・cache／失敗待ち／同時取得・所有者認証・ミオ専用境界・フィードがある場合も指示の公開検索語を使用することを確認する。実接続の結果・AWSでの確認は`sessions/2026-11-23-source-exploration.md`を参照。公開検索の成功と担当の投稿完了は別に確認する。

## 専属解説AIの時間差返信

`python -m unittest discover -s CloudBackend/tests -p test_knowledge_commentary.py -q`で固定ペア・10〜25分遅延・単独投稿除外・一回だけの返信・親消失／編集・解除・上限・再試行・中断をモック検証する。`swift test --filter 'CloudPostTests|AIPostDraftTests|CloudWorkspacePostTests'`で親子関係・返信来歴・出典・再取得の不変性と旧単独／共有投稿を確認。Webは`node --test CloudBackend/tests/test_admin_workspace.cjs CloudBackend/web-reading/views.test.cjs`で元投稿抜粋の表示と安全なエスケープを確認する。

## Webの簡易エラーログとAWS日別警告

`test_operational_logs.py`と`test_backend.BackendTests.test_operational_logs_owner_scope_and_private_s3_snapshot`で、所有者／admin scope限定、最大500件・取得上限表示、本文／入力の除外、非公開S3へのJSON保存、費用照会を発生させないことを確認する。`test_costs.py`で既存1回の費用照会をDAILYに変更し、日別内訳と月合計のdecimal集計・共有キャッシュを検証する。`node --test CloudBackend/tests/test_admin_operational_logs.cjs`でサービスごとの日額1 USD注意／3 USD警告、合算しないこと、日別未取得／古い日付の未確認表示を確認する。Webは既存React表示bundleへ統合する。実際の請求取得やAI生成をテスト目的で起動しない。

## 無料公開資料APIの10アカウント

`PYTHONPATH=CloudBackend/src:CloudBackend/tests:CloudBackend/scripts /private/tmp/secondbrain-depth-20261124-venv/bin/python -m unittest test_open_data test_public_feeds test_knowledge_discovery test_news_images test_persona_monitoring test_persona_history test_workspace -q`で取得先と人物の隔離、要旨／解説／統計の正規化、危険な画像URL・出典不一致の除外、画像なしでも本文維持、1,900文字以内の参照、57取得先のcacheページング、e-Stat非取得、37→47人の原子的登録と再実行保持を検証する。候補ZIPを先にimportして同じsuiteを実行する。本番API側に既存の画像設定引渡テスト1件の不一致があり、変更前ZIPでも再現することを確認。Workerでは71件成功。実資料取得・画像URLとcreditの確認は機械fixtureと分けて作業記録へ残す。

## 専属解説AIの引用投稿

`python -m unittest discover -s CloudBackend/tests -p test_knowledge_commentary.py -v`で、引用ID・全文／出典snapshot・parentIdなし・履歴・原子的成功・旧返信保持・引用への再反応防止と既存の予算／排他境界を検証する。`/opt/homebrew/bin/node --test CloudBackend/web-reading/views.test.cjs CloudBackend/tests/test_admin_workspace.cjs`で、本文後のカード・安全な文字列表示・全文と出典への委譲・snapshot欠落・旧返信表示を確認する。配布候補は既存の`SECONDBRAIN_ADMIN_DIR`指定を使用する。自然生成の実本文評価は隔離テストと別に記録する。

### 公開資料取得の失敗・意図的休止

`test_public_feeds`はHTTP403／timeout／形式不正の短い分類、応答本文・URL内の秘密値の非記録、失敗時の既存cache保持、成功後の診断解除を確認する。`test_persona_monitoring`はe-Statなどのdisabled／waitingKeyをfeedFailuresから除外し、feedPausedへ理由付きで分離すること、古いMIO_MONITOR保存値にも現在の休止設定を適用することを検証する。`test_knowledge_discovery`／`test_open_data`と合わせてAPI／Workerの配布候補で実行する。新しい取得周期・追加の有料AI呼出しは導入しない。

### 通常担当の順番保持と資料取得の復旧

`test_normal_rotation`で優先処理による時刻経過でも順番を保持すること、人物増減、予約失敗のrollback、同時選択のCAS、日次上限時に試行を消費せず進めることを確認する。`test_persona_monitoring`で緊急投稿が通常カーソルを変えず、同一hashが最大2試行で止まることを確認する。`test_open_data`でLoCの公式公開100件標本から8件ずつ巡回し、http書誌URLの固定hostでのhttps正規化、危険URL拒否、制作年と取得日の区別を検証する。NDLは最大16件・20秒の単一要求とし、既存parser・DTD拒否・担当隔離を維持する。通常の有料生成をfixtureテストで実行しない。本番ではCode SHA、対象2取得先のstate／参照件数、自然な定期実行で通常カーソルとJOBS／POSTSの対応を確認する。

### 画像OFFの記事と資料不足の補足

`test_backend.BackendTests.test_daily_blog_with_images_off_saves_body_without_image_calls_or_budget`は本文のみの記事・日次公開済みの原子的保存、画像API非呼出し・画像枠非消費・POST_MEDIAなしを確認する。画像ON時の従来の失敗／cleanup／最大3試行テストも実行する。

`test_public_feeds`のavailable predicateで紹介済み上位2件を除外して次の未紹介候補を選ぶこと、`test_source_evidence`で薄い根拠だけの補足・検索OFF／YouTube／専用API除外・1回の検索・ドメイン制限・私的情報の非送信・6時間cache・usage非二重計上・失敗待ち・予算停止伝播・cache保存障害時の結果保持を検証する。`test_backend`の薄い共有feed統合テストで、補足2出典と起点1件・合計3参照・検索usage保存を確認する。`test_generation_preflight`では対象の薄い根拠だけのpolicy更新を識別し、他のfingerprintを維持する。

既存test_blogの夜間休止テストは毎時天気・監視を含むworker入口ではなく、実際に休止する通常生成層を検証する。旧テストは変更前の本番APIでもmodel欠落で失敗することを確認して修正した。実データ検証は、有料の追加生成を行わない選択結果の照合と自然な定期実行の結果を区別する。

補足：`test_persona_monitoring`で、定時降灰予報の本文に現行警戒レベルが書かれていても新規緊急事象にしないこと、噴火速報は保持すること、日中の再試行は初回以降の通常枠を待ち、新規イベントと夜間再試行は従来どおり動くことを検証する。追加単体42件・候補API／Worker各46件成功。

## ISS-013 ローカル資料同期状態信号（未稼働）

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s CloudBackend/tests -p 'test_notes*.py' -v`。合成資料・一時フォルダ・mockのみで無変更／照合成功／明示的失敗、過去の成功時刻保持、機微値非保存、旧状態と稼働期待不明を検証する。実AWS・原本・Keychain・ログを使わない。ネイティブヘルパーへの接続は未実施。詳細は `sessions/2026-11-26-notes-sync-status-signal.md`。

## ISS-022 日次集計（合成データ・未配信）

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s CloudBackend/tests -p test_daily_persona_digest.py -v`。外部I/OなしでJST境界、確定件数の0/未取得、公開投影だけのおすすめ最大3件、ID/タイトル重複、同一期間の配信台帳判定を検証する。原子的な実送信予約・AWS取得adapterは対象外。詳細は `sessions/2026-11-26-persona-daily-digest.md`。

### ISS-022 取得アダプターと原子的予約

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s CloudBackend/tests -p test_digest_adapter.py -v` と既存 `test_daily_persona_digest.py` を実行する。合成ページ・隔離route・一時SQLiteの異なる2接続で検証。実AWS・送信・認証E2E・配布は含まない。詳細は `sessions/2026-11-26-persona-digest-adapter.md`。
