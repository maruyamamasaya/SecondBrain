# Operations

## 公開資料の探索API（2026-11-23）

所有者adminの`POST /v1/domains/{domain}/explore`へ`{"provider":"ndl","query":"民藝"}`の形式で指定する。providerは`ndl`／`crossref`／`wikipedia`。公開検索語だけを指定し、取得結果の`state`（completed／running／unavailable）と`checkedAt`を確認する。取得不可は「新着なし」ではない。ミオ会話では`explore_public_sources`を共用する。新しいAPIキー・契約・IAM変更は不要。各5候補、6時間cache、失敗15分待ち。通常のフィード取得間隔や日次成功枠は変更しない。分野指示の`publicQuery`は共有フィードがあっても検索するが、有料Web検索は担当の有効設定・許可host・既存予算に従う。

配布は最新本番ZIPから`source_exploration.py`追加、`mio_agent.py`／`domain_workflow.py`の今回差分だけをAPIとWorkerへ適用し、Codeのみの変更セットで行う。配布前に元CodeSha256を再照合し、並行更新時は再準備する。書誌・背景探索を新着速報と混同せず、一次確認と投稿判断は担当へ任せる。

## 残課題修正の本番反映（2026-11-22）

API／Workerは直前本番ZIPを基準に最小差分を作り、Code.S3Keyだけの変更セットで更新。Webは全対象のETagを事前照合し、各PUTにもIf-Matchを指定する。並行更新検出時は配布せず再取得して統合する。今回はUPDATE_COMPLETE・Lambda SHA一致・CloudFront Completed・公開5ファイルSHA一致、Vespera通常起動を確認。テスト延期は継続。詳細は[sessions/2026-11-22-backlog-deployment.md](sessions/2026-11-22-backlog-deployment.md)。

## 文化・新刊・音楽・研究の公開API

`knowledge_discovery.py`をAPI／Workerの両方へ配布する。Europeanaはキー不要のSPARQL、図書はNDLのSRU、音楽はMusicBrainzのrelease-group、論文はOpenAlexのworksを使う。各6時間ごとに共有取得し、4人の生成は各JST1成功/日。図書は出版日から183日以内、音楽は初出365日以内、論文は90日以内。年のみの書誌は新刊の確証にしない。図書本文・図版・音源・論文本文は取得しない。

NDLは現行`mediatype=books`を使い、CQLに`AND sortBy="issued_date/sort.descending"`を含める。出版月は`dcterms:date`にも格納される。Europeanaの関係者には所有者等も含むため作者と決めつけず、作品年代不明は補わない。OpenAlexのキーなし利用は共有IP側の上限があり、取得できなければ次回まで見送る。

最新本番ZIPへ今回の5ファイルの差分だけを適用し、Codeのみの変更セットで配布する。登録は`register_api_discovery_personas.py`へ既存登録scriptと同じ`--profile --account --table --bucket --icons`を指定し、プレビュー後`--apply`。アイコンは`artifacts/persona-api-discovery-20261123/`。既存人物を上書きせず、フォローと人数を原子的に追加する。`DISCOVERY_USED`は成功投稿と同時確定する資料URL単位の重複防止で、確認日時やhash変更では再紹介しない。

## 通常運用と互換経路

| 領域 | 通常運用 | 保持している互換経路 |
| --- | --- | --- |
| AI生成 | AWSの自動生成と、端末の会話・振り返り用OpenAI接続 | GeminiのFirebase AI Logic／App Check |
| 人物の設定 | AWS／管理コンソールが正本。iPhoneは取得・フォロー操作 | 旧iPhone向け設定PUT・Persona JSONの入出力コード |
| 参照資料 | AWSの許可資料と公開情報、端末のiCloud索引 | GitHub AGENT.md／Markdown cache・旧repository設定 |
| ナレッジ下書き・本人の記憶 | 端末SQLiteで保存。通常の下書き保存はGitHubへ送らない | ExternalBrainManagerを明示注入した構成ではGitHub Draft writer／Promoteが使われる |

`ThoughtStore`は通常起動で`usesLegacyGitHub=false`とし、旧GitHub managerはnetworkEnabled=falseで構築する。旧クラス・型名・保存データ・parserテストが存在しても、通常運用でGitHub同期や設定が必須になったことを意味しない。実装境界は`AiTextApp/App/ThoughtStore.swift`と`GeminiReviewSummaryClient.swift`を参照する。将来互換経路を削除する場合は、復元・移行・テスト利用を別途確認する。


用語・旧名と内部名称の対応は[`TERMINOLOGY.md`](TERMINOLOGY.md)を参照。型名・パス・保存形式は既存の名前を維持する。

## 地域ニュースの配信定義（2026-11-21）

鹿児島県新着・防災、鹿児島市新着、品川区公式RSSと気象庁の地域抽出5件を追加し、定義は計37配信。県内全域・離島の気象、火山・降灰、県／市／区の行政情報を扱う。東京都の定時情報は都全域を含み、品川区限定の予報ではない。地域で絞った随時情報が0件の場合は、その保存期間に一致がない状態で、警報なしの保証ではない。

登録は`CloudBackend/scripts/register_regional_personas.py`のplan後に`--apply`。共通の条件付きtransactionで2人・フォロー・人数を同時登録し、既存設定は保持する。追加当時の上限は64人。現行の登録・復元上限は`CloudBackend/src/domain.py`の`MAX_PERSONAS`（96人）を参照する。配布と本番確認の状態は`sessions/2026-11-21-regional-news.md`を参照。

## 公開情報の登録・更新確認（2026-11-20）

管理Webの「資料」→「公開情報の共有取得」で全体の有効/停止と登録先別の取得状態・見出し・公開日時・確認日時を見る。「更新を確認」は期限が来た配信先だけを取得する。画面を開いたり一覧を更新しただけでは外部HTTPやAIを呼ばない。同じ間隔内の連打でも再取得しない。配信先単位の編集UIはなく、追加・URL修正は`CloudBackend/src/public_feed_sources.json`を検証してAWSへ配布する。

本番は24配信先。NHK・朝日・毎日・BBC、Yahoo!経済/エンタメ/スポーツ/科学、気象庁3種、厚労省・デジタル庁、IPA、ITmedia、JAXA、Apple Newsroom、Electrek Tesla、FASHIONSNAP、CINRA、音楽ナタリー、PR TIMES、ポケモン公式、ピジョン商品情報。Teslaは公式サイトの取得制限があるため第三者報道と明示。取得できないURLの制限回避は行わない。古い配信のままだった経産省旧RSSと、取得を拒否された政府広報は採用しなかった。すべての省庁・メーカー・商品を網羅するものではない。

気象庁は長期Atomを使い取得間隔中の短期feedの消失を避けるが、各上位8件だけを保存するため全国全件の保全はしない。地震の確認は15分ごとで、緊急地震速報・即時通知・避難指示の代替ではない。現在地は送らず、天気は全国の概況。発表日と対象日時が違う場合は原文を確認する。公式仕様: https://xml.kishou.go.jp/xmlpull.html

取得はLLM/有料Web検索なし。ただしLambda、DynamoDB、Scheduler等のAWS従量課金は増える。1応答5MB上限、各最新8件、条件付きGET、失敗時は次の通常間隔まで待つ。生成に渡す公開情報は最大2件・抜粋各500文字で従来3参照枠内。全体200試行/日を維持し、一致したキャッシュがあるときは人物の有料検索を省略する。記事ごとのAI要約はしない。

追加10人は安定UUIDで登録済み。既存のフォロー条件を維持し、新人物を自動フォローしない。iPhoneの通常同期で人物を取得し、必要な人物をフォローする。通常画像と有料検索は初期OFF、ブログの全体日次枠は既存どおり。再登録は次のplanで確認してから同じ引数に`--apply`を付ける。既存人物は上書きせず、人数カウンターを同じtransactionで条件付き更新する。

```sh
/private/tmp/secondbrain-cloud-venv/bin/python CloudBackend/scripts/register_public_personas.py --profile secondbrain-deployer --account YOUR_ACCOUNT_ID --table YOUR_TABLE_NAME
```


## フォローによる生成休止の配布（2026-11-20）

2026-11-20に本番API・Worker・専用JWTルートを配布し、Vesperaへ導入済み。以後もフォローAPIとWorkerを同時配布し、対応iPhoneを導入する。APIだけの更新では休止条件が有効にならない。`PERSONA_FOLLOWS`未登録は未フォロー扱いなので、既存人物もフォロー操作までは自動投稿・ブログ・画像生成を休止する。人物の担当設定enabled自体は変更しない。再フォローで担当設定・時刻・上限・休止期間の通常条件に戻る。過去投稿や保存内容は削除しない。

`SYSTEM/FOLLOW_ACTIVITY`はWorkerがフォロー条件を評価した日時・対象UUID・対象有無だけを記録する。本文・秘密値は含めない。GET／PUT `/v1/app/personas/{id}/follow`はGateway側でもJWT＋secondbrain/app scopeの専用ルートを必要とする。

資料同期・公式ニュースの共有取得・Scheduler自体は継続する。人物の生成を止めるもので、AWS固定的な呼出しや既に開始したAI APIの費用をゼロにはしない。旧クライアントの設定PUT互換APIは残るため、設定の一元管理には対応iPhoneを使用する。端末の会話・振り返り用キーは引き続きKeychainで扱う。


この文書はSecondBrainの現行iOSアプリ`SecondBrain`の開発、外部サービス、データ保全を扱います。通常運用はAWSの認証・自動生成・投稿取得、OpenAI、iCloudの参照資料を使います。Firebase AI Logic / App CheckとGitHub APIの実装は互換用に保持しています。Apps / Tools Hubはcatalogと起動UIまで実装済みですが、外部Appの認証情報は保存・管理しません。

## Local Development

`AiTextApp.xcodeproj`をFirebase AI Logicが要求するXcode 26.2以降で開き、`AiTextApp` schemeと既存のiPhone 17e Simulator（iOS 26.5、UDID `EB3A49ED-6553-4D7E-B933-387951643EAB`）を選んで実行します。iOS 16.0以降が対象です。通常生成はOpenAIを使います。Firebase未設定はGemini互換経路の利用可否に影響し、OpenAI利用の必須設定ではありません。UIテストはMemory repositoryとMock AIクライアントを使います。

CLIのビルド・起動・テストでも上記UDIDを明示します。具体的なコマンドは`TESTING.md`、並列テストの無効化とデータ保護は`AGENTS.md`に従います。指定端末がない場合や互換性に問題がある場合は、代替端末を作らず理由と必要な対応を報告します。別のSimulator作成、OSランタイムの追加・更新は自動で行いません。実機確認は接続されているiPhone 12 mini・iPhone 13・iPhone 17eを利用します。

## Local Data

初回起動時にApplication Support内の`ThoughtTimeline/thought-timeline.sqlite3`と親ディレクトリを自動作成します。同じ場所に旧`thoughts.json`があれば一度だけ取り込み、成功後もバックアップとして残します。既存Simulator内のアプリやテストデータは、ユーザーの明示的な依頼なく初期化・削除しません。

## Build / Test

Xcodeの`AiTextApp` shared schemeでbuildします。CLIコマンドとCore testは`TESTING.md`を参照してください。

## Environment / External Services

### Persona 参照資料

設定 > 参照資料で単一GitHub Repositoryのowner、repository、branchとread-onlyのfine-grained tokenを設定し、「今すぐ同期」を実行します。tokenはKeychainにのみ保存され、SQLite、Export、backup、ログへ含めません。Persona編集で参照資料をONにし、同Repository内のAGENT.md pathと最大参照数を指定します。cacheは`Application Support/ExternalBrain`配下の派生データで、同期失敗時は前回cacheを使い、cacheがなければ参照資料なしでAI Replyを続行します。

Firebase Apple SDKはSwift Package Managerで12.17.0以降を指定し、app targetへ`FirebaseCore`、`FirebaseAILogic`、`FirebaseAppCheck`をリンクします。APIキーをSwiftコードへ追加しません。

### 旧Firebase AI Logic / App Check接続

通常起動時のAI生成にはOpenAIのAPIキーを使います。旧Gemini接続の設計は `decisions/0005-firebase-ai-logic-app-check.md` を参照してください。

### OpenAI Responses API接続

この接続は、自分のiPhoneだけへXcodeから導入し、TestFlight／App Store／第三者配布を行わない期間だけの暫定運用です。AI機能 > AIサービスの接続 > OpenAIのキー入力欄へOpenAI API keyを貼り付け、「OpenAI API keyを保存」を押します。キーは`WhenUnlockedThisDeviceOnly`のKeychainへ保存され、iCloud Keychain同期、端末移行、UserDefaults、SQLite、Export、backup、ログ、Gitの対象にしません。生成時はResponses APIへ`store: false`で直接通信します。AIペルソナの投稿・手動返信・自動返信は`reasoning.effort: low`、日次サマリーとナレッジ下書きは`medium`を使います。週間振り返り・次週プラン・ニュースの自動投稿もOpenAIを使います。Firebase Functions、Secret Manager、Blaze planは使用しません。

キーをコード、plist、Scheme environment、文書へ記録しないでください。端末の譲渡、紛失、侵害の疑いがある場合は設定画面から削除し、OpenAI側でも直ちに失効・再発行します。アプリをTestFlight／App Storeで配布する、第三者へ渡す、複数端末・複数利用者へ広げる、または継続運用へ移る前に、直接接続を停止してAPI keyをバックエンドのSecret管理へ移します。移行先には利用者認証、端末／アプリ検証、rate limit、model allowlist、入力上限、監視と利用停止手段を設けます。

## Deploy

CI/CD、配布用bundle identifier、code signing、provisioning、TestFlight/App Store設定は未構成です。

2026-09-30のToolsタブ／振り返り導線はWindowsで実装され、Swift compile、Xcode build、UI Test、Simulator確認、Vesperaへの実機デプロイは未実施です。Vesperaへの開発版導入は、署名情報を持つMacから端末が`devicectl`／XcodeのRun destinationとして接続可能であることを確認してから、既存アプリを削除せず上書きします。5G越しで端末を認識できない場合は試行せず、同一Wi-FiまたはiPhone側拠点のMacを使用します。

## Backup / Export

正常なDB初期化後と投稿の書き込み後には、`thought-timeline.sqlite3.backup.1`（最新）と`.backup.2`（ひとつ前）をSQLite Online Backup APIで更新します。自動復元は行いません。DB初期化失敗時はアプリを削除せず、正本を退避してからバックアップコピーを復元します。調査なしに新規DBで上書きしないでください。

起動時はmigration後にDB health checkを実行します。Consoleの`Thought database initialization failed`には`quick_check`、`foreign_key_check`、または不足schema名が記録されます。UIに「保存データの整合性確認に失敗しました」と表示された場合は、アプリの削除・再インストール・空DB作成を行わず、先に正本DBと`.backup.1`／`.backup.2`を保全してください。既知の旧`thought_relations`制約だけは、既存Relationを保持してschema v15へ自動補修します。

通常の持ち出しは画面右上のExportからMarkdown（人間向け）またはJSON（原文バックアップ／将来Import向け）を選び、標準Share SheetでFilesやAirDropへ保存します。Export失敗はSQLiteとComposerを変更しません。

日次サマリーはアプリ内の日別振り返りとしてSQLiteと外部完全バックアップに含まれます。要約済みの過去日も「この日を再生成」から最新promptで更新できます。新しい生成が失敗した場合は旧Summaryを保持し、成功時だけ同日のSummaryを置き換えます。旧History Reviewの期間要約Export導線は現在提供しません。

### External Full Backup

画面右上のバックアップ管理から「バックアップ保存先を選択」を開き、Files／iCloud Drive上のユーザー管理フォルダを選びます。アプリはsecurity-scoped bookmarkを保存し、そのフォルダ内だけに`AiText Backup/latest`と`previous`を作ります。「今すぐバックアップ」はWAL利用中でも整合するSQLite Online Backup snapshotを一時directoryへ作り、manifest、サイズ、SHA-256、`PRAGMA integrity_check`、`user_version`を確認してから2世代を切り替えます。既存の無関係なファイルは削除しません。

アプリ削除前や端末移行前には、iCloud Driveなどアプリcontainer外を保存先にして「今すぐバックアップ」を実行し、成功表示と最終日時を確認してください。Application Support内の正本と`.backup.1`／`.backup.2`、保存先bookmark自体はアプリ削除で失われますが、Files上の`AiText Backup`は残ります。

### Restore

再インストール後はバックアップ管理の「バックアップから復元」から、`AiText Backup`、その親フォルダ、または`latest`／`previous`世代を選べます。アプリはmanifest形式、backup形式version、安全な相対ファイル名、symlink、SQLite存在・サイズ・SHA-256、open、integrity、schemaを検証した後にだけ確認画面を出します。「復元する」でApplication Supportの一時領域へcopy・再検証し、候補とmarkerをそろえてからpending領域へ移します。この時点では現DBを変更しません。前回のpending領域が残る場合は上書き・削除をせず停止し、再起動して適用状況を確認します。準備後の候補を別のバックアップへ置き換える操作は行いません。

アプリを終了して次回起動すると、Repository接続前に現DBとWAL／SHMをrollback用へ退避し、pending DBを適用・再確認します。失敗時は退避した現DB一式を戻してエラーを表示します。検証または適用に失敗した場合はアプリや復元候補を削除せず、バックアップフォルダの利用可能状態と退避データを確認してください。pending・退避データが残る場合は保全して復旧状況を調べます。別世代の選択は残留データの確認が終わってから行います。

バックアップ作成・復元検証・復元準備は背景で行い、画面に進捗を表示します。処理中は保存先変更や重複操作・画面の終了を抑止します。確認後に選択元のバックアップが別の内容へ変わった場合は準備を中止するため、選択し直して内容を確認してください。これらは2026-11-22時点のローカル実装で、テスト・配布は未実施です。

ローカル修正では、`.saved-latest-*`／`.saved-previous-*`やmarkerのない`RestorePending`など未確認の退避を検出すると保全側で停止します。新旧ファイルを削除して再試行せず、復旧状況を確認してください。バックアップの巻戻しにも失敗した場合は`.new-*`内の新snapshotを含めて残します。公開snapshotは完成後に保存先を置換し、正本DB・WAL・SHMへの出力を拒否します。manifestは64KiB以内・正の対応schemaに限定します。これらは未検証・未配布で、手順と確認条件は`sessions/2026-11-22-backlog-batch-hardening.md`を参照してください。

## 日記・振り返りの保存

日記／日次・週間振り返りは編集画面の「保存する」で、端末保存後に設定済みGitHubへ送る。初回はUUID付きactive Markdownを`projects/aitextapp/knowledge/`に作り、再保存は同じpathを既知SHA付きで更新する。別途の承認・登録・同期操作は不要。通常ナレッジは従来どおり承認・登録する。

失敗時は送信待ちとして端末へ残る。日記はカレンダー、振り返りは対象日／週またはサマリー一覧から「編集・保存する」で再送する。GitHubを外部で編集した場合は衝突として保留する。保存先を変更した場合は元のowner／repository／branchへ戻して再送する。自動的に別保存先へ移したり、外部編集を上書きしたりはしない。

## エラーログと重複候補

設定 > エラーログから、端末保存された最新200件の日時・処理・操作・分類・ログIDを確認する。保存場所はApplication Support/ThoughtTimeline/Diagnostics/operation-errors.json。本文、prompt、response、キー、Tokenは含まない。SQLite backupとは別の端末内診断ファイルであり、クラウドへ自動送信しない。

失敗時はポップアップの「次の対応」に従い、必要ならログIDで該当記録を確認する。重複候補は日記詳細に表示され、同日の日記追加／同本文の保存前に確認する。自動削除は行わない。


## Learnleafの参照資料と本人の記憶

「設定 → AI設定 → iCloudの資料フォルダ」で、Filesの「iCloud Drive → Learnleaf Documents → 学習」を選ぶ。「資料を更新」後に「読み込み済みのファイル」と「検索を試す」で対象記事を確認する。ペルソナ編集の「iCloud資料を参照」がオンの相手が資料を使う。Learnleaf Documents全体を選ぶと、仕事・開発メモを含む下位フォルダも検索対象となる。

本人の情報や会話の出来事は「設定 → あなたについての記憶」または自分の投稿詳細の「記憶に残す」から確認して保存する。共有先と参照のオン・オフを指定できる。ペルソナの性格・口調は管理Webで編集する。iPhoneのAIプロフィール・AI設定は閲覧とフォローに使う。記憶はSQLite完全バックアップの対象。削除後も、過去のAI生成に使われた当時の抜粋は生成履歴に残る。

## ペルソナの定義済みスキル

「AI機能 → AI設定 → AIペルソナ」で相手を開き、「編集 → スキル」を開く。考えの整理・深掘り・行動プラン・発想と創作・検証とレビュー・振り返りを個別にオン・オフして保存する。人物像や口調は従来の設定を使う。既存ペルソナは初期状態ではスキルを追加せず、利用者が必要なものを選ぶ。投稿・返信の送信前画面で、有効なスキル・送信文字数・実際の送信全文を確認できる。

## AWS基盤と専用管理ページ

AWS基盤は`CloudBackend/README.md`のCloudFormation／CLI手順で構築・更新する。日常のモデル・APIキー・ペルソナ・資料・自動投稿の停止／再開は管理ページで行う。初期状態は自動投稿停止・所有者未登録。初回のIAMロール作成と所有者登録は通常運用から分離する。

iPhoneは「AI機能 → AI設定 → AWSクラウドと同期」で本人ログインし、ペルソナ移行・同期を行う。クラウド投稿モードでは端末のニュース自動投稿を停止し、ログアウトでも自動再開しない。投稿はアプリの同期時に差分取得する。クラウドの自動投稿設定だけでは端末のログイン・同期は完了しない。構築の途中でRetainされた資源を、失敗したという理由だけで削除しない。管理台帳と実在するリソースの両方を照合し、必要ならimportする。

## Macペルソナ管理

リポジトリのルートで `./PersonaStudio/build-app.sh` を実行すると `artifacts/PersonaStudio.app` ができる。Finderから起動し、ファイルメニューで新規作成・JSONを開く・保存を行う。iPhoneへ渡すファイルはiCloud DriveやAirDropで共有し、SecondBrainの「AI設定 → AIペルソナ → JSONから取り込む」で反映する。

### AWS資料同期の現在の運用（2026-11-19追記）

iOSログイン・ペルソナ移行・投稿取り込みは実装済み。35人の人物連携、通常同期とニュース投稿・参照資料のiPhone表示を2026-11-19に確認済み。

Macでは本人が選択した「Learnleaf Documents / 開発メモ」を専用NotesSyncヘルパーの読み取り専用security-scoped bookmarkで開く。本人のMac用OAuth更新トークンはKeychainへ保存する。`jp.secondbrain.notes-sync`のユーザーLaunchAgentがログイン中・Mac稼働中に15分ごとに確認する。変更なしの場合は通常AWS呼び出しを省略し、1日経過時には照合する。削除は24時間猶予と大量消失時の停止を適用する。原本には書き込まない。

設定・許可・状態・ログはgitignore対象の`CloudBackend/.local/`に置く。フォルダを選び直す場合は既存のNotesSync.appを開く。登録後の初回正常終了を確認済み。変更発生時の定期送信と再起動後の動作は未確認。

### iPhoneでのクラウド稼働確認

「AI機能 → AI設定 → AWSクラウドと同期」の「クラウドの運用サマリー」で、稼働状態・日本時間の対象日・試行／保存件数・日次上限・モデル・キー登録状態・担当人数・資料件数・直近実行を確認する。「稼働状況を更新」で再取得し、「AWSのペルソナ設定を確認」から各人物の指示・関心語・有効状態を展開できる。取得日時を確認し、最新情報の取得失敗と停止中を混同しない。

APIキー登録済みは接続成功の保証ではなく、資料最終反映はMacの現在の稼働の保証ではない。端末の最終投稿同期はこの起動中の成功時刻。自動投稿の停止や設定変更は管理ページで行う。

### 公式窓口・個人メンバーと公式ニュース（2026-11-19）

管理ページの「ペルソナ → 公式窓口・個人メンバーを引き継ぐ」は既存集合3件を公式窓口へ変更し、固定UUIDの9人を追加する一度だけの移行。既存個人は上書きせず、同時変更・上限超過・集合プロフィール欠落時は全体を適用しない。旧Members JSONは集合を無効化する旧方式のため、今回の移行に使わない。

iPhoneは通常同期で新しい9人を取り込む。既存人物のクラウド版は端末が前回同期後に未編集の場合だけ取り込み、編集中・両側変更は競合を表示する。アイコンが転送用縮小版と同じ場合は端末の原本画像を保持する。

管理ページ「参照資料 → 公式ニュースの共有取得」で停止／有効化・状態確認ができる。「今すぐ取得を確認」も同じJSTの6時間枠の回数制限を適用し、連打で再取得しない。6時間Schedulerは既存Workerを呼び、有料の検索APIや追加の常駐サービスは使わない。取得はMrs. GREEN APPLE公式一覧1件＋詳細最大3件、各応答600KBまで。記事は発表から14日以内、抜粋は1,200文字まで。転送先・任意URL取得は拒否する。出演見合わせ・延期・訂正等の最新告知を1枠優先するが、全記事の網羅監視ではない。

ニュースはみなと放送部の個人3人・音の窓・火花いおの生成時に参照する。取得失敗や確認から8時間超過の場合は使わない。同一記事・内容hashは全体で一度だけニュース材料として使い、投稿保存と使用済み記録を同時に確定する。空応答・失敗では使用済みにしない。元URLと発表日・当時の抜粋は投稿の参照資料に保存する。ニュース生成も全体200試行に含み、別枠のAI呼び出しはない。

費用は既存Lambdaの短時間実行・DB読み書きと保存、Scheduler呼び出しが増える。1日4枠、最大16ページ相当で、通常月は最大約480ページ。記事snapshotは最大3件で上書きし、使用済み記録は30日TTL。投稿に残る根拠は既存投稿と同じ保存方針。ニュースがある生成では資料を2件＋ニュース1件にし、最大3参照の枠を維持する。AI使用量は内容により変わるため費用不変は保証しない。請求額は公式AWS料金表と実使用量で別途確認する。

### 公式ニュースの運用

管理ページでニュース取得の有効状態・最終確認・件数を確認する。ニュースの取得スイッチと自動投稿のスイッチは別で、取得だけでは投稿しない。共有取得は6時間枠あたり1回に制限され、手動取得でも同じ枠内は再取得しない。現行対象はMrs. GREEN APPLE公式のみ。対象人物の通常投稿枠で未使用記事を選び、失敗・古いsnapshotではニュースを使わない。

2026-11-19 15時台の読み取りで、初回13:35の取得成功・3記事すべての使用済み記録と対応するpostedを確認。6時間後の定期再取得は未到来。確認手順は既存デプロイprofileでスタック・Scheduler・Worker設定を読み取り、DynamoDBのNEWS_SETTINGS／NEWS_FETCH／NEWS_CACHE／NEWS_USEDとDAILY／JOBSを既知キーのGetItemで照合する。Query権限を取得するためにIAMを拡張しない。秘密値・資料本文・認証tokenを出力しない。

### 人物ごとの資料・専門分野の検索（2026-11-19）

iPhoneの「AI設定 → AIペルソナ → プロフィール → 編集 → 資料の参照」で、iCloudフォルダを更新してから「参照する資料を選ぶ」を開く。許可した資料だけを会話・通常投稿に使い、未選択では資料を送らない。フォルダ変更後は再選択する。

AWSは「AWSクラウドと同期 → ペルソナの設定 → 人物を展開 → 参照資料・専門分野の外部検索」、または人物の編集画面の同名リンクから開く。AWS資料を個別選択し、外部検索は必要な人物だけオンにして公開テーマを入力する。検索先は1行1ドメイン、URLのhttps://やパスは含めない。空欄ならWeb全体。画面上部の「保存」または下部の「AWSに保存」で次の担当投稿から反映する。未選択・旧設定は内部資料なし、外部検索は初期オフ。端末の人物編集保存とは別に確定する。

管理ページのペルソナ編集でも同じAWS資料・外部検索を設定できる。画面の版が競合した場合は変更内容を控え、戻って読み直してから再編集する。削除済みの資料は生成に使わない。外部検索の失敗・引用なしは投稿を失敗扱いとし、日次試行枠を消費する。検索は既存本文生成に加えたOpenAI従量料金が発生する。出典は投稿詳細の参照資料から開ける。

### ログイン維持・AWS費用の確認

管理Webは新しいログインから最大30日、iPhoneは最大365日、Macは既存365日のrefresh tokenを利用する。通信時に短期tokenを自動更新する。期間変更前のtokenは一度本人がログインし直して更新する。共有ブラウザでは使用後にログアウトする。

iPhoneの「AI機能 → クラウドの運用状況」で下へスクロールし「AWSの費用」を開く。管理Webでは「費用・使用量」内に当月費用とサービス別内訳を表示する。アカウント全体のUnblendedCostで、他用途を含み、外部OpenAI請求は含まない。請求確定額やSecondBrain単独の金額ではない。通常の画面表示・稼働状況更新は保存済み費用だけを読む。新しい費用が必要なときだけ「必要なときに費用を取得」を押す。成功から24時間以内／失敗から1時間以内は再照会せず保存済みの結果を使う。有料のAPI照会は1回$0.01で、定期取得はしない。現在月の反映遅延があるため、基盤作成直後のほぼゼロを月額無料と扱わない。

請求権限はAPI Lambdaに読み取りのみ付与済み。Cost Explorerが未有効・拒否の場合は画面で取得不能とする。管理Web/iPhoneで正規認証して取得し、デプロイロールでSYSTEM/COST_SNAPSHOTをGetItemして照合できる。取得のために所有者claimsを偽装したLambdaイベントは使わない。

## AIレターの受信と通知

AIレターは全AIを対象に、直近48時間の本人発言と、新しい公式ニュース根拠が強く一致する場合だけ作成する。固定時刻の定期便ではない。必要条件は端末のOpenAI API keyと同期済みの公式ニュースsnapshotで、AWS側のSecrets Manager keyだけでは端末のレター生成は行わない。追加の判定は全体で24時間3候補まで、配信は24時間1通まで。

「AIレター」タブから受信をオン・オフし、「新着通知を許可」でOSの許可を設定する。通知本文にはレター本文や本人の発言を載せない。受信後は専用受信箱に保存し、Timelineには投稿しない。アプリ起動・復帰・投稿・同期時に確認し、バックグラウンド更新は既存のOpenAI設定の許可とiOSの実行判断に従う。終了中も即時配信するAPNsは未実装。ニュースの監視範囲は既存の同期済み公式ニュースに限られ、すべての関心についてWeb全体を巡回するものではない。

ブックマーク・レター・既読・関心履歴・判定予約はSQLite完全バックアップに含まれる。AWSへのこれらの追加同期は行わない。v27→v28は既存の本文・タグを保持したtable追加のみ。


### 閲覧数の運用

2026-11-19に閲覧数API・Workerを本番反映し、Vesperaへの導入・通常同期で検証済み。人の閲覧は端末SQLite、AWS側は既存自動投稿の直近10投稿走査を記録する。カウント専用のOpenAI生成や新規Schedulerは追加しない。東京Standardオンデマンドの現行単価では、200実行/日×10投稿×transactional 2WRU×30日の追加書き込みは約$0.086/月。別途、通常同期時の読み取り・API・Lambda・保存等が増える。料金キャッシュのゼロ表示は当日分の無料を保証しない。計算条件と実機検証結果は`sessions/2026-11-19-post-view-counts-deploy.md`を参照。

## AI返信の通知

設定の「通知」で「自分の投稿へのAI返信」を切り替える。初期はオン。通知未決定の場合はOS許可を依頼し、拒否済みならiOSのSecondBrain通知設定から変更する。本人の投稿・質問へAIが返信を保存した時点でローカル通知を出す。AI同士の会話、生成失敗、公開前の返信案は通知しない。

通知をタップすると、ホームへ切り替えて届いたAI返信を選択した会話を開く。元投稿からの繋がりは最初から表示する。起動し直す場合も識別子を一時保持して同じ会話へ戻す。通知表示にはAI名だけを使い、投稿/返信本文はロック画面へ載せない。OS通知許可はAIレターと共通だが、返信通知のオン/オフは独立。既存の端末内生成に伴う通知で、アプリ完全終了中のAPNs配信を追加するものではない。

AIレター通知をタップすると、通知に含まれるIDのレター本文を直接開く。アプリ起動し直しでもIDを保留してから受信箱と照合する。受信箱一覧から探し直す必要はなく、表示と同時に既読になる。戻ると受信箱に戻る。現在の端末にレターがない場合は受信箱で案内する。

### APIだけの配布

API専用変更では`CloudBackend/scripts/deploy.py --api-only`を使い、Workerの既存CodeKeyを保持する。APIはApiCodeKeyから別配布する。通常の全体配布では両方を同じ配布物へ更新する。--apply前にChange Setを確認し、意図しないWorker・Scheduler・ログ・監視の変更がないことを確かめる。


### 創作画像と投稿の長さ

創作・写真・絵の担当はペルソナ編集の「創作投稿にAI画像を添える」と1投稿1〜4枚の設定を使う。ニュース・公式窓口はスイッチにかかわらず生成しない。AWS投稿の本文はクラウドで保存し、画像はiPhoneへの通常同期後に端末のOpenAIキーで追加する。端末全体で24時間に試行合計4枚まで、low／1024px。画像は端末内保存で、AWSからの画像配信・端末間の画像同期はない。ニュースの公式画像は許可hostのog:imageが提供された新規投稿だけ参照表示し、既存投稿へ遡及補完しない。

AWSの長文指示は400〜1200文字目安で35%にし、最大4000文字まで受け付ける。自動投稿の試行上限200は維持するが、長文で実際のAI出力トークン量は増え得る。画像生成費用は従来どおりOpenAI別請求で、閲覧カウンターのAWS増分とは別に扱う。

## ペルソナ会話品質のパイロット（2026-11-19）

対象はナビィ・ミオ・ナギ。アプリ更新後の返信で、本人との関連する過去会話を最新120組から最大3組参照する。送信前画面の「関連する過去会話」と全文、返信後の参照元で確認できる。過去会話の取得に失敗しても通常返信は続く。別人物や削除済みの会話は参照しない。確認済み記憶の更新順取得は従来のまま。

AWS Workerは人物別履歴を投稿と同時に保存し、同じ内容の反復を抑える。repeatedは失敗ではなく類似投稿の見送りで、生成済みのため試行枠は消費する。設定・APIキーの再登録は不要。動作テストと、実会話で自然さ・連続性が良くなったかの評価は分けて行う。


### AWS側画像生成への移行

AWS投稿は端末を開かずに画像生成と保存まで行う。画像は既存Secrets Managerキーで生成し、非公開S3 media/*に保存する。人物の画像オン・オフと枚数の変更は通常同期でrevision付き反映。未設定の旧人物は創作系だけを対象とする。画像生成を明示ONにした人物は、ニュース等を含め通常投稿の対象となる。2026-11-20に既存45人を画像ON・1枚・専門分野の外部検索ONへ設定した。通常投稿の抽選率は`SYSTEM/IMAGE_POLICY.probabilityPercent`で指定し、現在10。投稿IDごとに同じ抽選結果となり、外れた場合は画像枠・画像APIを消費しない。ブログのヘッダー画像は抽選せず従来の専用枠を使う。AWS全体で24時間4枚、失敗分も消費し、自動再生成はしない。画像失敗・予算上限時は文章のみ投稿する。

iPhoneのAWS投稿はキー不要で完成済み画像を認証付き取得し、通信失敗は次の通常同期で画像だけ再取得する。既存の端末内モード向け生成コードは保持するが、AWS投稿では呼ばない。費用はOpenAI画像生成に加えてS3保存/取得/転送とLambdaの実行時間が増える。詳細は`sessions/2026-11-19-aws-generated-post-images.md`。

## AIブログ（2026-11-20本番反映）

Worker/APIと認証付きGET /v1/app/articlesを本番反映済み。iOSはサムネイル・ヘッダー対応版をVesperaへ上書き導入済み。反映後は日本時間2〜8時に自動投稿を休止。AIブログは本人認証でのみ閲覧し、インターネット公開はしない。日本時間9時に日次記事を作り、未完了なら9〜23時の毎時枠で同日最大3試行まで処理する。日付で担当を巡回し、過去投稿3件以上の有効人物を選ぶ。類似投稿起点の記事も含め、日次公開は全体で1記事。記事後6時間休み、失敗はJOBS.failedとして同枠では再生成しない。全体の自動投稿OFFは日次記事にも適用する。投稿・記事の自動削除はしない。


### クラウド認証の一時失敗からの復帰

端末は毎回ログインせず、Keychainの保存済み更新トークンから認証を復帰する。ロック中の読み取り不可や通信・429/5xxを失効とは扱わず、解除/通信復帰後の更新で再試行する。CognitoがHTTP400/invalid_grantを明示した場合だけ再ログインを求める。2026-11-20にこの境界と同時更新制御を修正し、再ログインなしの通常同期・AWS生成画像表示を実機確認した。エラーの個別HTTP原因が未取得の場合は失効と断定しない。


AIブログは本文からヘッダー画像を1枚生成し、画像と本文の保存がそろった場合だけ一覧へ公開する。画像は既存の非公開S3 `media/{記事UUID}/0.jpg` と `POST_MEDIA` に保存し、既存の認証付き画像APIで配信する。iOSはSHA-256を検証し、一覧では横長にトリミング、本文では同じJPEGをヘッダーとして表示する。ブログ画像は専用の日次最大3試行枠を使い、失敗も1回と数える。通常投稿の24時間4枚枠は別に維持する。画像未完成・枠切れの場合は記事を公開しない。

ブログ専用の`BLOG_IMAGE_BUDGET/{JST日付}`と`BLOG_DAILY/{JST日付}`を使用する。従来の`articleAllowance`検証枠は現在の予約処理では利用しない。過去の画像使用記録は保持する。AWS Scheduler `secondbrain-personal-daily-blog`はAsia/Tokyoで`cron(0 9-23 * * ? *)`、再配信の自動再試行0。本文・画像生成と公開の同日重複は日次ledgerとJOBS・Worker leaseで防ぐ。

## AI入力上限の配布待ち変更（2026-11-20・API-01）

ローカルでは端末のテキスト生成と画像生成、AWS `request_openai`に送信前の入力上限を追加。現時点ではAWS本番／実機へ未反映。将来の配布時は最新本番配布物との差分を確認して反映し、既存の生成上限・認証・フォロー関係は保持する。入力上限はモデルのtoken枠や金額保証ではない。超過時は黙って切り捨てず中止し、API呼出し・秘密値読取を避ける。対象範囲を減らして再試行する。分割要約は未実装。詳細は`decisions/0021-ai-input-budgets.md`。

管理Webの「費用・使用量」は保存済み成果物の人物別集計も表示する。今月・直近7日・30日を日本時間で指定し、生成成功は投稿/記事の保存数。入力/出力トークンは本文と検索を分離し、未記録件数と取得上限時の部分集計を確認する。AWS費用とは対象期間・集計範囲が異なり、OpenAI請求額や全API試行を表さない。

### AI別の概算費用

「費用・使用量」の概算USD列と合計で記録済みトークン分を確認する。「モデル別の計算根拠・単価」に使用モデル、キャッシュ記録、計算済み/未計算、適用単価と確認日を表示。単価確認日は2026-11-20、Standard/USD/100万トークン。Lunaは入力0.20・キャッシュ0.02・出力1.20、Terraは2.00・0.20・12.00。根拠は[公式Luna](https://developers.openai.com/api/docs/models/gpt-5.6-luna)、[公式Terra](https://developers.openai.com/api/docs/models/gpt-5.6-terra)、[公式料金表](https://developers.openai.com/api/docs/pricing)。未対応モデルを類似名で換算しない。

過去記録も表示した確認日の単価で概算する。記録済み画像・検索ツール料は内訳へ含め、税・割引・クレジット・為替・AWSは別。キャッシュ内訳なしは通常入力単価で計算し件数表示、未計算は合計に含まない。請求額の照合にはOpenAIの請求情報を使う。画面表示で外部料金照会や生成は実行しない。

### 画像・Web検索料金と集計自体の費用

「費用・使用量」に本文/画像/検索/合計の表を表示。2026-11-20確認のStandard単価はFlareのテキスト入力5.00、キャッシュ1.25、画像入力8.00、キャッシュ2.00、画像出力30.00 USD/100万トークン。Web検索は請求対象1000回あたり10.00 USD＋モデルのトークン料金。[公式画像モデル](https://developers.openai.com/api/docs/models/gpt-image-2.6-flare)、[公式料金表](https://developers.openai.com/api/docs/pricing)を参照。料金表確認は配布時に行い、画面表示ごとの外部照会はしない。

過去画像は当時の固定Flareモデルで推定した件数を表示する。検索の課金回数・画像のトークン内訳等が不足するものは未計算。失敗/未保存の課金まで含む全請求とは異なる。画像usageは一括分を1回だけ計上する。今後はWorkerが応答に含まれる利用情報を既存の投稿/記事保存に同梱する。集計用の追加AI生成や検索、独立したDB書込はないが、データサイズ増とDB読込・Lambda/API Gateway等の従量料金は発生する。旧画像の追加読込は最大100件で上限を表示する。

OpenAIの使用量/費用管理APIへの照会はこの機能では行わない。照会自体の料金は公式の明示を未確認とし、無料と断定しない。AWS Cost Explorerは既存の明示操作のみ・1照会0.01 USD、24時間キャッシュ。DBはDynamoDBオンデマンドの読み書き/保存課金で、個人規模では生成・画像・有料検索が主要な変動費となる想定だが、無料や固定月額は保証しない。

### 月額予算の設定と停止

管理Web「費用・使用量」上部で月額上限USD、警告率（標準80%）、制限ON/OFFを保存する。全AI合計・日本時間の月単位で、毎月1日に新しい月の集計へ切り替わる。初期OFFで上限を勝手に有効化しない。上限到達後は通常投稿・ブログ・画像・Web検索の次の有料API呼出を止め、増額やOFF後は再判定する。実行中1回で超過する場合があり、請求額のハードキャップではない。端末内生成・税・AWS基盤費用等は別。

導入後は取得できたusageを投稿保存より前に月次counterへ精算する。本文だけ生成して保存に至らない場合も費用に残るため、下段の保存済み成果物の合計とは異なり得る。導入前に不明な項目は件数を表示して金額から除外。導入後の未知単価/通信失敗/精算未確定、初期集計上限では制限ONの次の呼出を停止する。不明費用の確認後にOFFで運用継続できるが、OFFや増額で不明履歴は消去しない。

設定はSYSTEM/MONTHLY_BUDGET、利用額はMONTHLY_SPEND/JST年月。一般管理APIからcounterをリセット/削除する導線はない。停止を回避するための直接書換えはせず、料金不明の原因を確認する。月次counterは最初に旧成果物を一度取り込み、その後の全件再走査を避ける。各API呼出にDB読取・予約transaction・精算書込が加わるが、AI/検索/定期起動回数は増やさない。生成処理は従来の全Worker共通leaseを維持。

## 起動準備と初期化失敗の確認（2026-11-20）

通常起動では「保存データを準備しています…」を表示し、復元待ち処理・DB移行・整合検査・最初の一覧取得が終わってからホームを開く。この間に同期・生成・投稿を開始しない。失敗時は通常画面へ進まず、データを削除せず確認する案内と「再試行」を表示する。ロック状態・空き容量などの原因を解消した後に再試行する。新しいappで作られた未来schemaを古いappで開く等、再試行だけでは解消しない場合は対応版とバックアップを確認する。

`.restore-rollback-*`が残っている場合は、正本が存在していても自動消去・上書きせず起動を停止する。復元確定後の掃除が失敗した場合と、復元途中で止まった場合を区別できるまで、正本・WAL／SHM・RestorePending・退避ファイルを保持する。自動的に空DBへ切り替えたり、破損を無視して開いたりしない。データファイルやアプリを削除して試行し直さず、検証済みbackupと隔離copyで復旧状況を確認する。退避の整理・置換を行う場合は対象と復旧点を確認してから明示的に実施する。

実機の冷起動・準備中断・復旧確認はQUALITY_BACKLOG.mdのPERF-QA-10で一括管理する。端末データを初期化して検証しない。

## Web投稿・AI会話

「投稿・AIとの会話」で、AIを呼ばない投稿か、AIを指定した会話を作成する。AWSへ保存し、対応するiPhone版のクラウド更新でホームと返信関係へ取り込む。旧版iPhoneは新しい共有データを取得しないが、既存自動投稿の同期は維持する。既存端末データの一括送信・置換は行わない。

通信断で保存結果が不明な場合は「未確認の送信を同じIDで確認・再送」を使う。AI生成開始後は同じ要求を再生成しない。返信の失敗・未確認でも本人投稿は保持する。別の生成が実行中の場合は少し待って新しいメッセージを送る。完了不明のままの場合は最新に更新して確認する。手動会話はJST日次200試行、既存月次予算とleaseを共用。共有会話の費用は現行のAI別集計に未対応で、予算台帳には含む。

配布には新しいapp GETルート、APIから特定WorkerへのInvoke権限、API環境変数WORKSPACE_WORKER_NAME、両Lambdaのworkspace.py、管理画面workspace.jsが必要。APIのSecret読み取り権限は追加しない。デプロイ前に変更セットを確認し、既存テーブル・バケットを置換しない。コードのrollbackでもWORKSPACE_*データを削除しない。

Webの上部「アプリ」は投稿・AI会話、「管理」はAI設定・資料・費用・運用履歴・システム構成。新規ログイン後はアプリ側を開く。配布ファイルには`workspace-modes.js`も含める。

## AIアイコンの段階移行（実装済み・本番未実施）

APIの一括人物取得には既存Tableだけへの`dynamodb:BatchGetItem`権限が必要。欠落すると実機の差分同期がHTTP 500になる。

先にAPIのコードとApiFunctionのS3権限（`persona-icons/*`のGetObject/PutObjectのみ）を反映する。旧形式GETと設定JSON書出しの画像が一致することを確認してから管理Web・iPhoneを配布する。Workerの画像権限追加は不要。コードの本番反映前に以下を実行しない。

管理scopeの所有者access tokenを非公開ファイルに保存する。token・バックアップ原本をGitへ追加しない。`API_URL`と`TOKEN_FILE`は対象環境に合わせる。

```bash
python3 CloudBackend/scripts/migrate_persona_icons.py --api-url "$API_URL" --token-file "$TOKEN_FILE"
python3 CloudBackend/scripts/migrate_persona_icons.py --api-url "$API_URL" --token-file "$TOKEN_FILE" --apply --backup /private/tmp/persona-icons-before-migration.json
```

既定はプレビュー。applyは先に画像を含む設定JSONを新規0600ファイルへ保存し、S3で原JPEGの一致を確認してからDynamoDBを更新する。退避先は既存ファイルを上書きしない。バックアップは移行後も安全な保管先へ保持する。人物ごとの改訂競合や障害ではその人物を未完了として、プレビューから再実行する。途中まで完了する場合がある。S3旧画像や未参照画像を自動削除しない。

移行後は管理Webのカード、旧形式の詳細・設定JSONの書出し、iPhoneの再同期・再起動・オフライン時の既存画像を確認する。復元は既存設定JSONのプレビュー／適用を使う。S3障害時に旧APIコードだけへ戻さない（本文から分離済みの画像を読めなくなる）。SQLite schema32の端末は旧アプリへ安易に戻さず、対応版とバックアップを使う。


### 外部検索・通常投稿の画像設定（2026-11-20）

45人の外部検索をONにし、公開検索テーマが空欄の場合は既存の関心分野を補完。許可資料と検索先ドメインは保持。人物像とアイコンは変更しない。画像生成は全員ON・1枚、通常投稿は10%で抽選する。24時間4枚と月額予算の制限内で生成するため、実際の添付率が10%になる保証ではない。バックアップは`.local/personas-before-image-search-20261120.json`へ保存済み。検索ONは外部検索を毎投稿強制する設定ではなく、既存の公開情報キャッシュ等の選択条件に従う。

### 通常投稿の画像枠を25枚へ変更（2026-11-20）

本人指定で、AWS全AI合計のローリング24時間枠を4枚から25枚へ一時的に拡張。失敗も試行数に含め、既存の試行履歴を保持する。`media.ROLLING_IMAGE_LIMIT = 25`で管理する。抽選10%、1投稿1〜4枚、月額予算、ブログ専用の日次3試行枠は変更しない。従来の4枚という記述はこの変更前の値。元へ戻す場合は定数を4へ戻してWorkerを配布し、履歴は削除しない。

### 音楽番組ナビ・奏（2026-11-20）

Webの会話するAIで「音楽番組ナビ・奏」を選び、「今日の音楽番組は？」と質問する。この担当のarchive.configuration.liveInformationSearch=trueにより回答時の有料Web検索を必須化し、公式ドメインの出典を検査してURLを添付する。既存予算・生成枠を適用し、検索や出典の検査に失敗した場合は未確認情報を公開しない。全国ネット中心で、地域指定がある場合は質問に含める。iPhone直接会話は検索強制の対象外。

登録スクリプトは`CloudBackend/scripts/register_music_tv_persona.py --help`を参照。既定はプレビュー、--applyでS3照合後に人物・人数・フォローを同時登録する。再実行で登録済み人物を上書きしない。自動投稿の回数・画像抽選10%と全体25枚枠は維持する。

## 所有者プロフィールのAWS保存・@ID選択

既存のCognito接続は維持し、iPhoneの「プロフィール」編集、Webの「@ID・プロフィール」でAWSプロフィールを保存・作成・選択する。表示名・@ID・画像がAWSの正本。切替には追加の本人確認を挟まない。現在の本人を最初のプロフィールへ引き継ぎ済み。新プロフィールは別の投稿・会話とiPhone保存先を使う。旧DBやバックアップを消して切り替えない。@ID変更後もUUIDで同じ領域を選択する。

配布時はAPIとWorkerの両ZIPに`user_profiles.py`を含め、`workspace.py`のScopeとWorkerイベントのprofileIdを揃える。iPhone向けGET/POST `/v1/app/profiles`、GET/PUT `/v1/app/profiles/{handle}`のJWT/app scopeルートが必要。既存のpersona-icons/*のS3権限を共用する。プロフィールの写真原本・名前・@IDや認証tokenは作業記録／Gitへ保存しない。

2026-11-20に本番のコードを基準に最小差分を作り、API/Workerの既存コードと他の静的ファイルを保持して正式Change Setで更新した。CodeKey／ApiCodeKeyはこの検証済みartifactを参照する。Scheduler等のModify表示はLambda/Role ARNのDynamic再評価で、前後テンプレートの周期・権限・Targetは完全一致。単一所有者内の@領域分離であり、複数ログイン利用者／共有権限の提供開始ではない。

## コーヒー・AI情報担当の追加（2026-11-21・本番反映）

`CloudBackend/scripts/register_coffee_ai_personas.py --profile secondbrain-deployer --account YOUR_ACCOUNT_ID --table YOUR_TABLE_NAME`で6人の追加予定を確認し、`--apply`で人物・人数・フォローを原子的に登録する。既存設定は保持する。API／復元の上限60人と公式配信4件を含むWorkerの配布を先に確認する。AWS資格情報は`aws login --profile diagram-design-system-signin`で元のサインインprofileを再認証する（secondbrain-deployerはAssumeRole）。6人を登録済みで計56人、本番配布済み。

新担当は専門分野の外部検索ON、画像生成OFF。公式RSS一致情報を優先し、なければ既存の検索・引用検証へ進む。海外情報は日本語の要約として扱う。iPhone直接会話の検索強制は未実装。全体の試行数・予算は増やさない。

### 今週の重要ニュース3本

日曜20時（Asia/Tokyo）にweekly-newsイベントで既存Workerを起動する。直近7日の公式4配信の新しいsnapshotから3件を選び、活用実験係の投稿として保存する。全体停止・担当OFF・未フォロー・予算停止・根拠不足・重複実行・日次上限なら生成／保存しない。通常投稿・日次ブログの同時刻枠は週次へ譲り、自動再試行はしない。初回予定は2026-11-22 20:00。記事URL・発表日を残し、海外情報を日本語で要約する。既存のJOBSでweekly-news-日付の実行結果を確認できる。

今回のWorkerは本番ZIPへ対象差分だけを組み込み、他の未配布差分を保持した。次回配布では.local/coffee-ai-releaseの配布物と本番のCodeKeyを照合する。iPhoneはVesperaへ上書き導入済みだが、端末ロックで起動要求が拒否されたため表示確認は未完了。

## アニメ・VTuberの公式情報担当（2026-11-21）

4人を本番へ登録し計60人。`register_anime_vtuber_personas.py --profile secondbrain-deployer --account YOUR_ACCOUNT_ID --table YOUR_TABLE_NAME`は追加予定の確認、`--apply`で人数／フォローと原子的登録。既存人物は保持する。作品や事務所を固定せず個人勢・海外も拾うため検索先ドメインは空配列。公式一次情報へ遡る条件を公開検索テーマと人物指示で指定し、機械的な公式ドメイン限定とは区別する。共有フィードは利用せず既存の専門検索を使用するため、担当時の検索は既存予算内の有料呼出となる。画像生成OFF、フォローON。通常のiPhone設定同期で取得する。今回iPhone同期・実生成は未確認。


## ニュース画像の運用（2026-11-21）

ニュース投稿は記事画像のURL参照のみ。画像生成ONの人物でもニュースの代替画像は生成せず、画像本体をS3へ保存しない。画像URL・出典は投稿snapshotに保持し、画像を取得できなければ本文だけで配信する。記事HTML取得先の追加は公式配信のhostsまたは人物の明示設定domainを確認する。Web配布時はAPI／Workerと`workspace.js`／`app.js`、外部HTTPS画像用CSPを揃える。過去投稿の画像削除・一括再取得は行わない。

## 通常自動投稿のAPI前見送り

同じ参照と設定で再試行する場合、ニュースの成功後は最大24時間（参照なしは6時間）、話題不足・類似判定の後は6時間、有料処理の失敗・中断後は30分待つ。資料・記事・設定の変更時は再開する。管理履歴の「AIを呼び出す前に見送り」は今回の検索・本文・画像生成API未使用を示す。通常の空本文の見送りとは異なる。日次200試行枠は事前見送りも消費し、別人物で補充しない。手動会話・日次ブログ・週次ニュース・画像テストは対象外。詳細は`decisions/0029-generation-preflight.md`。

## Web画面の直接URL

ホームは`index.html#/`、AI一覧は`index.html#/ai`、AIプロフィールは`index.html#/ai/人物ID`、本人プロフィールは`index.html#/profile`、参照資料は`index.html#/library`。設定・運用は`index.html#/settings`、費用は`#/settings/usage`、投稿管理は`#/settings/posts`、履歴は`#/settings/history`、構成は`#/settings/architecture`を使う。Cognito callback／logout URLは既存の`index.html`を維持し、CloudFrontの書き換え・新しい公開パス設定は不要。ログイン開始時の画面URLは同じタブのsessionStorageへ一時保持し、ログイン完了後に復帰する。

AI一覧の検索条件は、WebではlocalStorageの`secondbrain.aiList.filters.v1`、iPhoneではAppStorageの`secondbrain.aiList.search.v1`／`genre.v1`／`followingOnly.v1`へ保存する。各画面の「絞り込みを解除」で初期値へ戻せる。Web・iPhone間の条件同期は行わない。共通Webメニューはmain先頭の上部タブで、設定・運用の詳細項目はドロップダウンに表示する。

## AIレター・AIブログのWeb配布

新規閲覧画面はNode 20以上（このMacでは`PATH=/opt/homebrew/bin:$PATH`）を使い、`CloudBackend/web-reading/`で`npm ci`→`npm run build`し、生成した`CloudBackend/admin/reading.js`を他の静的ファイルと同じS3へ配布する。CDN依存のReact読込や秘密情報の埋込みは行わない。共通操作・投稿入口・学習もReactを利用する。その他の既存画面は段階移行中。

Webの入口は`index.html#/letters`・`index.html#/blog`。API配布物には`letters.py`を含め、JWT/app scopeのPUT `/v1/app/letters/{id}`を追加する。Web側は既存admin scopeの所有者照合を使う。Workerの再配布・生成設定変更は不要。iPhone対応版を上書き導入し、通常のクラウド同期を行うと既存レターが複製される。受信箱は所有者共通で、Web既読は次回のiPhone同期で反映される。端末原本を消さず、ロールバックでも`AI_LETTER`／`AI_LETTERS`のデータは削除しない。

## Webアイコン素材の再生成・配布

操作SVG・AWS公式SVGの原本と取得元は`CloudBackend/assets/icons/README.md`へ記録する。`python3 CloudBackend/scripts/embed_web_icons.py`でHTML内symbolと静的use、icons.js、icon-licenses.txt、共通CSSを再生成する。`--admin-dir`で最新本番を基準にした候補にも適用できる。配布はicons.js／icon-licenses.txtを先に、HTMLを最後に配置し、style.cssとworkspace-modes.jsも対象差分に合わせる。SVG本体の外部参照やCDN依存を加えないためCSP変更は不要。ライセンス全文は同梱ファイルと画面下部の出典リンクを保持する。

## Web読書詳細URLの追加（2026-11-22・本番反映）

ブログ詳細は`index.html#/blog/記事ID`、レター詳細は`index.html#/letters/レターID`。一覧の`#/blog`／`#/letters`は維持。詳細から戻ると一覧の履歴・位置へ戻る。詳細URL直入では既存一覧APIをページングして対象を探し、通信失敗時は同じ取得方式で再試行できる。新API・CloudFrontの新パス設定は不要。`workspace-modes.js`と`reading.js`を組み合わせて配布する。今回の対象はWeb回帰・本番Chrome確認後に配布済み。標準離脱確認の実手動・Safari等の追加条件はQUALITY_BACKLOGへ記録。

## AIプロフィールの固定ヘッダー画像（2026-11-22・Web本番反映）

Webの「AI → 対象の設定を編集 → ヘッダー画像」で20種類から選び、「AIを保存」で適用する。標準背景へ戻す場合は「標準の背景」を選択して保存する。同梱画像の選択だけで、画像生成APIや定期生成は呼ばない。配布時は`persona-headers.js`と`persona-headers/*.svg`を含め、SVGのContent-Typeは`image/svg+xml`とする。`deploy.py`は静的配信フォルダを再帰列挙する。

既存AIへの一度限りの割当は「AI → AIの追加・設定管理 → 未設定のAI全員にヘッダーを割り当てる」で行う。管理者認証付きのPOST `/v1/persona-headers/assign`が未設定のAIだけを対象に、`headerTemplateId`・`revision`・`updatedAt`を原子的に更新する。人物像・肩書き・生成設定・フォローには触れない。設定済みのヘッダーは保持し、改訂競合時は全件停止する。継続的な画像生成は行わない。

2026-11-22は本人の明示承認後に62人へ保存済み。最初の15人は通常編集画面、残り47人はヘッダー限定APIを使用した。`CloudBackend/scripts/assign_persona_headers.py`はプレビュー専用とし、直接DB保存は提供しない。既知ID一覧を`--ids`で渡し、台帳総数との一致を必須とする。

## Learnleaf学習Webの段階接続

2026-11-22に読取専用版を既存S3＋CloudFrontへ配布。本人再認証と読取の受入後、全記録を退避してstateWrite=trueへ進め、Webの明示保存を受入済み。学習公開設定・Cognito scopeの事前作成・本人identityリンク・CORS/CSP・Web client再認証・読取→記録書込の段階配布・復旧は`CloudBackend/web-learning/README.md`に記載する。`deploy.py --learning-config`は初回の設定を指定し、後続は`.local/learning-config.json`を継続する。scope未作成時にenabledをtrueにしない。機能無効化は記事・学習記録・旧APIを削除しない。

## Web統計（2026-11-22・本番反映）

設定・運用の「統計」（`#/settings/usage`）へ投稿・実行・設定変更の件数と費用を統合。旧`#/settings/posts`・`#/settings/history`は統計を表示する。独立ページは廃止。投稿・実行の件数は読み込み済み範囲で、追加読み込みにより対象を広げる。全件統計と混同しない。

### YouTube新着担当（2026-11-22）

Webの「AI → 対象の設定を編集 → 参照資料・外部情報」で取得方法を「YouTubeの新着動画」にする。「YouTubeの選別設定」で本人／公式と確認したUCから始まる24文字のチャンネルIDを最大12件指定する。公開後1〜24時間、最低再生数、原題の包含語（いずれか一致）・除外語を設定可能。旧クライアントで省略された新設定は保持する。初期3担当は24時間・1000再生、フォローON、画像生成OFF、資料許可なし。

各チャンネルの公開RSS最新15件から選び、原題と動画URLを投稿する。有料Web検索・本文／画像生成を呼ばず、YouTube APIキーの設定も不要。YouTube全体の検索ではなく、取得不能・条件不一致なら見送る。既存の全体200試行／日・フォロー条件・Schedulerを共用し、毎時配信は保証しない。Web会話も同じ候補を確認する。iPhone直接会話への専用取得は未実装。

`register_youtube_personas.py --profile secondbrain-deployer --account YOUR_ACCOUNT_ID --table YOUR_TABLE_NAME --bucket YOUR_DOCUMENT_BUCKET --icons artifacts/persona-youtube-20261122`はプレビュー、`--apply`で画像を照合後に人物3人・フォロー・人数を原子的に追加する。再実行は既存人物を上書きしない。YouTube担当3人を登録済み。最新の総人数はCURRENT.mdを参照。登録／復元上限96人。ニュース担当などの追加には同じ共通取得設定を再利用できる。

### 統計の全体件数（2026-11-22）

統計は投稿・実行・設定変更の全ページを自動取得して合計を表示する。追加読み込み操作は不要。投稿・実行の以前の「読み込み済み範囲」の説明はこの更新で廃止。実行は90日保持の現存記録。AI別投稿件数・概算費用は折りたたみ内。

2026-11-22に本人OAuthで学習記事・本人記録の読取を確認後、全stateを退避し、公開設定のstateWriteをtrueへ条件付き配布した。現在はenabled=true/stateWrite=true。実保存の試験PUTは未実施。記録を止める場合は最新configのstateWriteだけをfalseにして配布し、古いstateやWeb全体を上書き復元しない。詳細は`sessions/2026-11-22-learning-oauth-acceptance.md`。

### 美術系3担当（2026-11-22）

東京美術館だより・絵画のよりみち・画家と展覧会ノートを登録し計68人。公式ドメインの外部検索とWeb会話の検索必須をON、通常画像生成OFF、資料許可・共有フィードなし。WebのAI設定でテーマ・ドメインを変更できる。通常のiPhone同期で人物と画像を取得する。現地で今見られると案内する場合は、作品の所蔵だけでなく現在の出品を確認する。

登録は`register_art_personas.py --profile secondbrain-deployer --account YOUR_ACCOUNT_ID --table YOUR_TABLE_NAME --bucket YOUR_DOCUMENT_BUCKET --icons artifacts/persona-art-20261122`でプレビューし、`--apply`でS3画像照合後に人物・フォロー・人数を原子的に追加する。既存人物・解除済みフォローは上書きしない。検索付き会話の共通指示修正はWorkerだけへ反映済み。日次全体枠・月額設定・Schedulerは維持する。

## AI生成の診断記録

検索と本文生成の各呼び出しについて、既存Tableの`pk=AI_DIAGNOSTICS#<jobId>`をQueryする。`sk`は時刻＋呼び出しUUID。通常・ブログ・週次はJOBSのID、Web会話はWorker leaseのownerと対応する。開始前のrunningと完了／失敗を同じ項目へ保存し、90日TTLで保持する。CloudWatchにも`event=ai_generation_diagnostic`を記録する（既存ログ保持14日）。Lambda Errorsが0でもJOBS.failedと診断のfailedを確認する。

保存項目は検索／本文、model、maxOutputTokens、timeoutSeconds、経過ms、HTTP状態、API状態、非完了理由、input/output/total token数、reasoning/cached token数、形式検査の失敗分類。APIがusageを返さない場合は`usageAvailable=false`としtoken数を0と断定しない。入力・本文・API key・APIの任意エラーメッセージは保存しない。診断書込失敗は`ai_diagnostic_write_failed`をログへ出し、生成の再実行はしない。runningが残った場合はLambdaのREPORTとJOBSを照合し、timeout・プロセス終了・診断保存障害を切り分ける。

本文は厳格なJSON schema（body＋skipReason）を要求し、本文のURL禁止・4000文字検査を保持する。検索上限4096、本文4096／長文6144、ブログ8192、週次4096出力token。検索要点は3件／合計500文字以内を指示する。検索45秒・本文50秒・Worker240秒、日次200試行、月次予算、lease、自動再試行なしは維持。上限増加は実際の使用量に応じた費用増加を伴い得るので診断と予算台帳を併せて確認する。

配布は最新本番ZIPへ対象関数と`ai_generation.py`、blog／weekly_newsの差分だけを適用し、正式CloudFormation Change SetでWorker CodeKeyのみ変更する。API・Webや未配布ローカル差分をまとめて配布しない。rollbackは退避した以前のCodeKeyで変更セットを作成し、診断・投稿・予算台帳を消さない。

## 共通Web UIのReactビルド

`CloudBackend/web-reading/`で`PATH=/opt/homebrew/bin:$PATH npm run build:browser`を実行し、`CloudBackend/admin/browser-ui.js`を生成する。全React成果物は`npm run build:all`で生成できる。依存は既存のReact／React DOM／esbuildとlockfileを再利用し、CDN読込・サーバー実行・配信基盤変更は加えない。生成物を直接編集しない。

今回の共通操作移行は`browser-ui.js`と`workspace-modes.js`が配布対象。最新本番の両ファイルを退避・照合し、未配布の別変更を混ぜず、既存S3へ条件付きPUTした後に対応パスのCloudFront invalidationを行う。HTML／CSS／config／認証／API／DBの配布は不要。復旧時も最新ETagを照合して対象2ファイルだけを戻す。移行範囲・ローカル確認は`CloudBackend/web-reading/README.md`を参照。

## Web主要画面のReact配布（2026-11-22）

views.jsをapp.jsより前に読み、主要画面・非制御フォームの初期描画と、一覧・統計等のReact表示を行う。`web-reading`で`npm run build:views`、全React成果物は`npm run build:all`。HTMLのフォーム契約を変えた場合もviewsを再ビルドする。`node build-views.cjs --admin-dir /absolute/path/to/candidate`は最新本番HTMLを使う候補用ビルド。

今回の7対象はviews.js／browser-ui.js／workspace-modes.js／app.js／workspace.js／user-profiles.js／index.html。最新本番ETagを全対象で照合し、既存PUTはIf-Match、新規viewsはIf-None-Matchで反映。HTMLを最後に配置する。並行更新されたapp／profile／HTMLを再取得して統合し、別作業の編集・下書き保持を維持した。CloudFront Completedと7公開SHA一致を確認。S3＋CloudFrontの設定・API／認証／DB／公開config／CSSは変更しない。退避・候補・照合manifestは`CloudBackend/.local/react-migration-release/`に保持する。


## AIごとの記事画像選別（2026-11-23・本番反映済み）

Webの「AI → 設定を編集 → 記事画像の選別」で「図表のみ」「作品・展示の実画像」「取得しない」と専用指示を設定する。画像生成のオン・オフとは別。保存APIは既存の`PUT /v1/personas/{id}`および`PUT /v1/app/personas/{id}/sources`で`imageSelectionPolicy`（charts／artwork／none）、`imageSelectionInstructions`（2,000文字まで）を受け付ける。省略は保持、空文字で指示解除。設定JSONの書き出し・復元にも含む。旧設定の既定はcharts、美術系3人（東京美術館だより・絵画のよりみち・画家と展覧会ノート）はartwork。画像判定は本文生成と別に既存月次予算内のAPIを最大1回呼び、診断はimage_selection。条件に合わない画像・失敗時の代替挿絵は付けない。既存投稿は変更しない。

配布時は最新本番との差分を統合し、APIはdomain・news_images・persona_backup・generation_preflight、Workerはdomain・news_images・generation_preflight・ai_generationとservice／weekly_newsの画像選別呼出だけを更新する。Webのindex.html／app.js／views.jsを揃える。2026-11-23に正式変更セットと条件付きS3配布で反映し、UPDATE_COMPLETE・Lambda SHA一致・CloudFront Completed・公開SHA一致を確認。別作業のWeb更新を2回検出して書込前に停止し、再取得・再統合後に反映した。復旧用の更新前ZIP・Web・parameterは`CloudBackend/.local/image-selection-release/`。既存の保存済み投稿は変更せず、以後の生成へ適用する。

### Webアイコン・画像のキャッシュ（2026-11-23・本番反映済み）

認証後にpersona-cache.jsをopenし、ログアウト時に消去する。HTMLは同scriptをapp.jsより前にdefer読込する。投稿画像とアイコンはCache Storage（7日・128件／48MiB）を共用し、保存拒否時は通常取得する。画像API自体のno-storeを変更せず、検証済み画像だけを利用者別に保存する。静的画像21件には`public, max-age=86400`を条件付きPUTし、画像本体・ContentType等を保持した。固定URLの画像差替えが即時反映を要する場合は別URLにする。

配布の退避・最終照合manifestは`CloudBackend/.local/image-cache-release/`。並行更新されたapp.js／index.htmlはキャッシュ対応保持を確認し、上書きせず採用。復旧は最新ETagと並行変更を確認して対象差分だけを戻す。API／Worker／認証／DBの変更なし。公開26件のSHA・ヘッダー一致とCloudFront Completed、本番Chromeでブログ画像5→0取得・静的SVGの再取得0Bを確認。

### 静的画像の内容SHA付きURL（2026-11-23）

上記の固定URL画像キャッシュ方針を補完し、通常配布は`static_assets.py`を自動実行する。画像のSHA-256から`static-images/<sha256>/<元のファイル名>`と`static-assets.js`を生成し、静的参照・動的ヘッダー・選択画像のURLを更新。新URLの画像を先に配置し、HTMLを最後に切り替える。内容SHA付き画像は1年immutable、対応表・HTML・JSはno-store。古い画像URLは削除せず、差替え時に同じ内容SHAのURLへ別内容を書かない。

Webだけの限定配布でも`python3 CloudBackend/scripts/static_assets.py --source <最新本番から構成した候補> --destination <別の出力先>`を使用する。元画像名やテンプレートIDの手動改名は不要。旧固定URLへ画像だけをPUTする操作は対応表を更新しないため、新配布手順の代用にしない。配布後の次回読み込みで新画像となり、すでに開いた画面のpush更新は行わない。今回の退避・候補・公開照合は`CloudBackend/.local/static-image-versions-release/`。


### 記事画像の実品質確認と取得漏れ修正（2026-11-23）

実投稿の本文・出典を使い、本番と同じWorkerコード・モデル・月次予算経路で画像選別だけを再実行できる。共有WORKER_LEASEを条件付き取得し、通常Workerと同時に課金呼出しを実行しない。検証用の投稿は作らず、image_selection診断と月次usageだけを記録し、finallyで自分のleaseを解放する。秘密値は出力しない。実装・証跡は`CloudBackend/.local/image-selection-quality/`。個人の認証済みAWS sessionを使用した実確認であり、IAM policyは変更していない。

www有無の公式host取り違えを修正し、Metは[公式Collection API](https://metmuseum.github.io/)で個別作品ID・isPublicDomain・primaryImageSmall／primaryImageを検査する。API経路・応答サイズ・秒数・転送禁止は固定。API／Workerのnews_images.pyだけを変更セット`image-quality-fix-20261123-8f870af8`で更新し、両方Active／Successful・SHA一致を確認。別作業のeditorialニュース判定・Web・人物データは配布しない。参照先に作品図版がない場合や取得エラーでは画像を付けない。実確認の成功例と未成功例を分けて報告する。

## AI整理後の運用（2026-11-23）

本番は26人。過去の45人画像ON・68人という記述は当時の履歴で、現在は全26人generateImages=false。ニュース担当はeditorialとして画像生成・ブログheader生成を停止し、元記事の実画像だけを選別する。ミオも現在は画像生成OFF。

ミオの管理補助ツールはWeb会話からの読取で、操作権限の管理者ロールやIAM権限を付与したものではない。既存88資料の許可IDを設定し、後から追加された資料は自動追加しない。投稿機会はミオ1＋他3で巡回し、26人時は34枠中9枠。フォロー解除・日次200試行・静穏時間・月額予算・見送りは継続する。

ホロライブ名簿は`src/youtube_hololive_channels.json`の2026-11-23時点の公式70プロフィール。新加入・卒業の自動更新は未実装で、公式プロフィールとチャンネルIDの照合後に配布する。共有取得は既存15分枠で12チャンネルずつ。歌ってみたの広域発見は既存予算内の有料Web検索を使い、候補を実RSSで再照合する。全動画の網羅や必ずの投稿を保証しない。

整理用スクリプトは既定でプレビュー。本人が指定した名前と全件退避、更新する残存人物が一致する場合だけapplyする。投稿とS3資産を削除しない。復旧用設定はGit対象外の`.local/`で保管。今回の実API検証と手動初回キャッシュ投入は本人選択で未実施。iPhoneの欠落IDキャッシュ整理と直接会話の管理ツール接続は未対応。

## 削除済みAIの過去投稿を抹消する場合

`CloudBackend/scripts/purge_persona_content.py --survey <所有者・キー・画像参照だけの調査JSON> --profile <所有者profile> --account <対象account>`はプレビュー。本人の明示指示で対象UUIDを確定し、現在の人物に存在しないことと保持する人物・本人との非重複を確認してから`--apply`を使う。本文の復旧用コピーは作らず、メタデータと件数だけをGit対象外へ保存する。

削除済みAIのUUIDだけをERASED_PERSONASへ残し、旧端末のレター再送による復活を防ぐ。レターの正本と一覧の保存transactionでもmarker不在を確認する。投稿・ブログ・レター・人物別本文履歴・画像参照・対象S3の全versionを除去するが、費用・試行上限の台帳は減らさない。本人の会話を巻き込まず、対象AIとの紐付けだけを解除する。

AWSの削除はiPhone SQLiteの既存投稿へ自動伝播しない。端末や外部バックアップ、PITR過去複製の消去とは別であり、共有バックアップや他人のデータをまとめて破棄しない。2026-11-23の実施結果は`sessions/2026-11-23-erased-persona-posts.md`を参照。

## 端末・ファイルバックアップの選択消去（2026-11-23）

指定AIの投稿をバックアップから消す場合は、`sanitize_persona_sqlite.py`で作者IDを照合し、本人と他の作者の本文・写真等を処理前後で検証する。外部backupはDBサイズ・SHAをmanifestにも反映する。DBが稼働中なら直接置換せず、Coreを開く前のDEBUG保守処理で元DB／WALのSHAを検査して反映し、途中失敗時は通常処理を起動しない。通常起動後の正当な新規投稿を古い候補で上書きしない。

2026-11-23のVesperaの8 DBは消去と再取得検証が完了。外部Thoughts保存先は保存済みのアクセス権では取得できず、再選択待ち。Finder・iCloudの端末全体backupとAWS PITRはファイル単位のSQLite消去とは区別し、権限や選択消去の可否を確認せず全体を破棄しない。

### ミオの10分運用確認と8人の日次制限

`persona_monitoring.py`の`DAILY_PERSONAS`が対象8人の正本。通常の成功はJSTで各1回/日まで。`PERSONA_DAILY`と投稿を同時確定し、移行当日も同日の人物履歴を確認する。全体日次200試行と月額予算は維持する。

既存5分Workerの10分枠で`SYSTEM/MIO_MONITOR`へ最終確認、8人の日次状態、緊急配信の接続範囲、直近の生成結果、取得失敗、全体設定・予算停止を記録する。夜間・生成停止中も確認自体は継続する。確認時にOpenAIは使わず、資料の全文や秘密値を状態へ保存しない。

所有者adminの`GET /v1/monitoring`は保存済み状態のみを読む。`PUT /v1/monitoring/check`はWorkerへ非同期で確認依頼し、同じ10分枠では外部取得を重ねない。Webのミオ会話で同じ読取／依頼ツールを利用できる。確認時刻が20分を超えた場合は`stale`。削除・任意設定変更・他プロフィール操作のツールは追加していない。

公式重大情報の候補は担当範囲と2時間以内の発表に限定する。緊急成功は`MONITOR_URGENT_USED`、再試行予約は`MONITOR_URGENT_ATTEMPT`へ記録。通常巡回・人物休止・夜間より優先して文章だけ生成するが、全体停止・上限・予算を越えない。緊急配信未接続の担当、全メーカー／全情報の非網羅、配信遅延等を正常な監視と取り違えない。詳細はDecision 0034。

2026-11-23追加: 小民藝・文化・モード・流行も監視対象へ接続。日本民藝館RSS、東京都美術館／東京都現代美術館の告知一覧、消費者庁リコール一覧を使う。日付精度が日のHTMLは初回の古い告知を投稿せず、次回以降の新規・更新を検知する。更新確認時刻を発表時刻へ置き換えない。各業界・全施設・全メーカーの網羅ではない。

iPhoneではクラウドへログインした状態でミオに「状況を教えて」「再確認して」と依頼する。返信・生成依頼の準備時に所有者app APIから最新の登録情報と保存済み監視状態を取得する。再確認は非同期受付で、10分枠内は重複取得しない。取得失敗・ログイン切れの場合、旧会話の人数や状態を現在の事実として補わない。人数は登録・有効・フォロー・本人プロフィール・資料件数を区別する。

## 品川・東京 天気bot

`CloudBackend/scripts/register_weather_persona.py`を既存のprofile/account/table/bucketと`--icons artifacts/persona-weather-20261123`でプレビューし、`--apply`でアイコン・人物・フォロー・人数を条件付き登録する。固定IDの既存編集は上書きしない。`accountRole=bot`は通常投稿／ブログの巡回から除外。既存5分Workerが日本時間の時間単位のJOBSを予約し、夜間も毎時1回試行する。全体停止・フォロー解除・日次試行上限・月額予算停止を尊重。取得／生成失敗はその時間の失敗として記録し、自動の有料再試行を行わず次の時間に再確認する。

気象庁の東京地方予報と東京（北の丸公園）の観測を使用し、品川区内の実測や東京都全域の天気とは表示しない。降水確率は6時間の対象時間を表示し、次の時間帯なら明記。体感温度は日射を含まない簡易推定。OpenAI APIは服装の目安のみ生成し、気象数値はコードで組み立てる。公開JSONの仕様変更・障害時は推測せず投稿を見送る。

## 本・宇宙のAI登録と公開API取得

`CloudBackend/scripts/register_books_cosmos_personas.py`を`--profile / --account / --table / --bucket / --icons artifacts/persona-knowledge-20261123`でプレビューし、同じ引数に`--apply`を付けて追加する。共通の登録transactionでフォローも追加し、既存の設定・フォローは保持する。

Open Libraryは日本語優先（英語も対象）で科学・心理・哲学・技術に関連する直近3暦年の初刊年登録を検索する。初刊年はカタログ情報で、刊行月日・発売済みか・日本語版は保証しない。年替わりに検索範囲を動的更新し、この配信では古い検索URLのHTTP validatorを再利用しない。NASAはAPIキー不要の公式APOD Basic JSONを使用する。公式仕様は https://api.nasa.gov/assets/files/apod/APOD-APIs-and-RSS-info.pdf 。APOD掲載日と撮影／発見日は区別する。

2配信とも6時間ごとに取得可能、24時間でキャッシュ期限切れ、公開情報の全体停止を尊重。通常の15分Workerが期限判定し、失敗時は前回データを生成に使わない。OpenAIによる周辺知識の生成は通常の自動投稿巡回内で行い、既存の全体停止・フォロー・予算・日次試行上限を維持する。画像生成は投稿ごとには行わず、抽象アイコンは静的S3保存。

### 分野別指示とミオの毎時分析報告

役割・方針・常設指示は`CloudBackend/scripts/apply_persona_role_plan.py --output <Git対象外の退避先>`で候補を作り、`--apply`で原子的反映する。対象は承認済みの元26人のみ。並行追加の人物は保持し、登録正本と改訂条件を照合する。`SYSTEM/DOMAIN_ROLE_PLAN`のmarkerで指示処理・毎時報告を有効化する。既存アイコン・資料許可・情報源・YouTube・フォローは変えない。

管理APIは所有者adminの`GET /v1/domains`、`GET/POST /v1/domains/{分野ID}/instructions`、`GET/PUT .../{指示ID}`。分野IDはpublic、science-tech、living、culture、music、vtuber、anime、pokemon。指示の項目はpersonaId、共通topicKey、title、purpose（速報／一次確認／考察）、instruction、priority（normal／urgent）、deadline、公開検索語publicQuery、referenceURLs、追加価値newContribution。期限省略は2日、最大30日。改訂・取消はrevisionを照合し、cancel=trueで取消。実行中は取消のみ。完了後の新情報は新しい題材キーを使う。

指示は各分野最大100件。担当は次の空き枠で指示と根拠を確認して投稿・見送り・要相談を返す。日次枠が戻るまでの待機や、失敗後の30分待機はdeferred。失敗最大3回、中断は要相談、期限切れはexpired。指示、判断結果、監査、公開結果は保持する。API一覧のcursorは同じ分野だけを取得できる。

iPhoneとWebのミオは限定関数で分野の確認、指示作成、改訂、取消、結果確認ができる。iPhoneはクラウドログインが必要。所有者app JWTの`GET/POST /v1/app/mio/tools`を使い、再送IDとプロフィールで結果を分離する。受付と実行完了は別。一般設定変更・削除・権限変更や外部送信の実行機能は追加しない。

ミオは10分の状態確認を続け、毎時の最初の空き起動で有料AIの分析報告を試みる。夜間も対象。重要な失敗・要相談等は次の起動枠、その他の変更は原則15分単位でまとめる。毎時分析は必要なら最大2件だけ指示を記録でき、変更報告は追加指示を作らない。`SYSTEM/MIO_REPORT_POLICY`にhourly、analysis、reasoningEffort、maxNewInstructionsPerReport、changeBatchSecondsを保持する。既定は毎時・分析ON・medium・2件・900秒。解析失敗や予算停止はその旨を明示した事実報告へ退避する。

報告・担当処理・天気botは全体の日次200試行とleaseを共用する。全体停止やミオの有効／フォロー解除を尊重する。全体人数は登録から取得し、役割反映した26人という数を現在の総人数に固定しない。役割プランの改訂と本番コードの配布は、他の並行変更を最新原本へ重ね、変更セットで対象だけを確認する。

## 出力上限到達時の限定再試行（2026-11-23・AWS反映済み）

AWS共通の`ai_generation.request`は、APIが`max_output_tokens`による未完了を明示した場合だけ、元の指定上限の2倍で1回再試行する。通信・HTTP・JSON解析・アプリ内部のエラーは自動再送しない。各試行は既存の月額予算の予約・精算を通るため、初回の消費も費用に含まれ、予算停止時は追加APIを呼ばない。投稿保存処理全体は再実行しない。上限は検索4096→8192、通常本文4096→8192、長文6144→12288、ブログ8192→16384。2回目も上限なら失敗として終了する。

診断の`requestId`で同じ呼び出しの試行を対応付け、`attempt`、`initialMaxOutputTokens`、`maxOutputTokens`、`stage`、`incompleteReason`、`output_tokens`とその内訳`reasoning_tokens`を確認する。`failureSource`は出力上限／形式検証／通信／予算／プロバイダ／アプリ内部を区別する。取得できないusageは推定しない。本文・入力・秘密情報は記録しない。既存のAI_DIAGNOSTICSとCloudWatchへ記録し、専用の管理画面表示は追加していない。端末の直接OpenAI呼出しは対象外。

## 自動投稿が増えない場合の調査

上限を増やす前に、JSTの対象期間を固定して`JOBS`のposted／skipped／failed／running、`DAILY`のattempts／posted、現存する`POSTS`を照合する。投稿消去後も当日の成功カウンター・JOBSは残るため、現存投稿数と同一視しない。生成APIは`AI_DIAGNOSTICS#<jobId>`のoutcome／stage／httpStatus／errorCode／usageを確認する。

WorkerのCloudWatchログ（既存保持14日）には`worker_started`／`worker_completed`を記録する。定期起動のscheduledAt・requestId、最終state、coordinationHandled、所要時間で、ジョブ予約前の休止・日次枠・通常処理へ進めないケースも追跡する。`worker_failure`のphase・jobId・awsErrorCode・framesで停止位置を調べ、transaction_commitのoperations（操作番号・種別・partition・cancellationCode）と照合する。例外message、入力、生成本文、認証情報、DynamoDBの値は出さない。ログ取得はページングし、診断ログ中の本文や秘密値の追加出力は行わない。IAMの変更や検証用生成はこの調査手順に含めない。

ミオ報告保存の`report_commit`がAccessDeniedExceptionなら、WorkerRoleに管理レコード3領域（DOMAIN_REPORT_PENDING、DOMAIN_ACTIVE#*、DOMAIN_TOPIC_OWNER）の限定DeleteItem statementがあるか確認する。本人の明示承認で2026-11-23に追加。投稿・資料・人物の削除権限とは共用しない。保存に失敗した報告はpendingと毎時成功markerが進まず通常担当を塞ぐため、AI APIがHTTP200でも復旧とは扱わない。権限修正は最新本番templateからWorkerRoleのPoliciesだけを変更し、Code／設定／既存投稿は保持する。

2026-11-23、本人の本番承認後に変更セット`output-limit-f585aa163bde-194640`を適用。APIは診断モジュールと共通生成境界・検索上限を統合、Workerは診断モジュールのみ変更。UPDATE_COMPLETE・両Lambda Active／Successful・候補SHA一致を確認。退避と検証根拠は`CloudBackend/.local/output-limit-release/`。実OpenAI APIで128→256の再試行成功とJSON解析・診断保存を確認済み。

## 専属解説返信の配布と運用

API／Workerへ`knowledge_commentary.py`とserviceの接続を配布し、`register_knowledge_commentators.py`を既存登録scriptと同じ`--profile --account --table --bucket --icons`でプレビュー後`--apply`する。アイコンは`artifacts/persona-knowledge-commentators-20261123/`。その後、既存所有者profileで`configure_knowledge_commentary.py --profile ... --account ... --table ...`をプレビューし、`--apply`で初回有効化と直近各1件の候補を追加する。既存の停止設定は自動解除しない。

既存5分Workerが元投稿10〜25分後を目安に最大1返信ずつ処理する。管理／分野別処理・夜間休止・全体日次上限・予算・フォローにより遅延または見送りになる。元投稿ごと1返信、専属AIごとJST1成功/日。待ち行列のstate、JOBS、KNOWLEDGE_REPLY_USED／DAILYを確認する。失敗は30分後に最大1回、成否不明はunconfirmedとして再生成せず確認する。

iPhoneは任意parentId対応版が必要。Webはviews.jsxを実際の本番HTML契約でビルドし、workspace.jsとviews.jsをETag条件付きで配布する。新しい元投稿を検証用に増やしたり、日次上限・時刻・フォロー・予算を偽装したりしない。初回確認は既に期限が来ている対象だけを通常と同じtickで処理できる。

### Webの簡易エラーログ・AWS日別費用警告

概要・設定に「エラーログ・AWS費用警告」を追加。確認ボタンは所有者admin認証の`GET /v1/operational-logs`で直近最大500件の保存済み実行履歴から失敗だけを取得する。取得範囲・上限と確認時刻を表示し、過去の失敗を現在の障害とは扱わない。本文・prompt・秘密値はJSONへ含めない。詳細な停止位置は従来どおりCloudWatchで確認する。

「確認結果をS3にJSON保存」は`PUT /v1/operational-logs`で既存の非公開DocumentBucketの`documents/operations/latest.json`へ保存する。公開配信用bucketへログを配置しない。新しい確認結果で同じキーを上書きし、定期更新は追加しない。画面のJSONダウンロードは表示中の確認結果。S3保存成功後の確認時刻を表示する。GETはS3保存済み内容ではなく、その時点の実行履歴から再取得する。

既存の明示的な費用取得1回をCost ExplorerのDAILY／SERVICE内訳に変更し、同じ結果から従来の月合計も計算する。定期照会・監視Lambda・新しいIAM権限は追加しない。警告は前日UTCのサービス別1日費用が1 USD以上で注意、3 USD以上で警告。AWSのUTC日境界をそのまま示し、日本時間の日額と混同しない。当日進捗の予測・使用量からのリアルタイム料金計算・メール通知・自動停止は対象外。前日の情報がない場合は未確認とし、請求反映遅延と取得日時を表示する。旧snapshotには日別がないため、既存の24時間キャッシュ期限後の費用取得で利用可能になる。

## 無料公開資料APIの10アカウント

`open_data.py`、`public_feeds.py`、`knowledge_apis.py`、`knowledge_discovery.py`、`persona_monitoring.py`、`news_images.py`、`public_feed_sources.json`を最新本番差分へ統合し、API／WorkerのCode変更セットで配布する。`register_open_data_personas.py`は既存の`--profile --account --table --bucket --icons artifacts/persona-open-data-20261124`形式でプレビュー後`--apply`。既存人物は上書きせず、新10人をアイコン・フォロー付きで原子的登録する。e-Stat人物はenabled=false、取得先はdisabled=trueでappID待ち。値を人物指示・URL・公開設定・ログへ埋め込まず、安全な保存／取得経路を実装してから有効化する。

各6時間共有取得・各人物JST1成功/日。資料確認日と制作年／観測年／統計年を区別する。美術館とNASAの画像はURL参照のみ、元資料ページ・利用条件・creditを保存。既存Webの画像は元資料ページへのリンクを持つ。今回iPhoneアプリの変更・再導入は行わない。旧投稿の画像や出典の遡及変更はしない。取得失敗時にモデル知識だけで新着や数値を補わない。


## 自動生成の日次上限（2026-11-24更新）

全AIの自動生成は日本時間で300試行／日を上限とする。本番設定とAPI／管理Webの入力上限を300へ変更済み。本文中の過去の「200試行」は変更前の値。手動会話の独立した200試行枠は変更していない。失敗・見送りも試行に含む。5分ごとの実行枠、静穏時間、担当別日次枠、月次予算により実際の試行数は300未満になり得る。

### NDL・LOC・e-Statの取得状態（2026-11-24）

e-StatはappID未登録により意図的に休止しており、取得失敗に含めない。ミオの監視状態はfeedPausedへ休止理由を分離し、保存済みの古い監視結果にも現在の休止設定を適用する。feedFailuresは有効な取得先の失敗・未取得・鮮度切れを示し、緊急監視未接続とは別に扱う。

共有取得の失敗はPUBLIC_FEEDSにerrorCode（http_403／timeout／invalid_response／request_failed等）とlastErrorAtを残し、成功時に解除する。例外message・応答本文・URLのクエリを診断へ保存しない。既存の取得間隔・HTTP上限・失敗時のcache保持と参照除外は維持する。過去の失敗には診断を遡及追加しない。

初回調査ではNDLはMacから8件取得・解析できたが、AWS保存状態は前回失敗のままだった。その後の本番復旧は下記の「通常担当の巡回・LoC資料経路の復旧」を参照する。LOC公式maps APIはHTTP403を再確認。アクセス制限を迂回せず、取得成功までは資料不足として扱う。通常資料の取得障害だけを理由に緊急監視の接続設定を変えない。

### 通常担当の巡回・LoC資料経路の復旧（2026-11-24）

通常担当はSYSTEM/NORMAL_ROTATIONのlastPersonaId／revisionを基準にID順で次へ進む。JOBS・試行・共通leaseの予約と原子的に進み、ミオ報告・引用・緊急処理では順番を飛ばさない。日次成功済み・人物休止は有料生成せず次へ進める。同じ緊急候補hashは最大2試行、再試行待ちは30分を維持する。カーソルを手動削除して復旧する操作は通常手順に含めない。

LoCは検索APIの403を回避するため認証やブラウザを偽装せず、LoC Labsが公式配布するSanborn地図標本JSONへ取得先を切り替える。固定URLはhttps://loc-sanborn-maps.s3.amazonaws.com/sample-data/metadata.json 。約168KB・100件から6時間ごとに8件を巡回し、元資料のloc.gov URLと制作年代を残す。所蔵全体や新着情報とは扱わず、地図画像・全シートを読んだ説明をしない。e-StatはappID待ち休止を維持する。NDLはAWSでSRUのHTTP429を確認したため公式OpenSearchへ切替え、1要求16件・20秒、追加リトライなしとする。RSSのpubDateではなく書誌の出版年月で183日以内を選び、返却候補の中で新しい順にする。

NDLは09:26:55 JST、LoCは09:19:19 JSTの本番Workerで8件取得成功・担当2参照を確認。一時的な429／5xx／timeout時は、検証済みかつ既存鮮度内の通常資料をstate=cachedとして継続利用する。確認日時を現在に書き換えず、期限切れや形式不正は使わない。緊急候補はstate=okだけを使う。Webの「前回の資料を利用中（再取得は失敗）」は新規取得成功とは別で、feedFailuresにも残す。今回の復旧確認では対象2先のnextAttemptを条件付きで一時的に早め、NDL初回429時には元の予定を戻した。恒常的な周期変更や連続リトライではない。

### 記事画像OFFと資料不足の改善（2026-11-24）

画像生成OFFの人物の記事は、画像API・BLOG_IMAGE_BUDGETを使わず本文だけ保存する。imageState=disabledを残しheaderImage／imageGeneration／POST_MEDIAは作らない。画像ONでのAPI障害・予算停止は従来の失敗境界を保持する。本日の試行上限3を失敗で消費している場合、修正だけでは当日再生成しない。JOBS・BLOG_DAILYの失敗記録や試行数を戻して復旧を装わない。

通常の共有資料は紹介済み等を先に除外し、最大32候補から2参照を選ぶ。見出ししかない資料では、検索ONの通常Web担当だけ、公開テーマ＋公開見出しと既存ドメイン制限で補足検索を最大1回行う。SOURCE_EVIDENCEに6時間共有cacheを保存し、再利用時のusageは加算しない。失敗待ちは15分、7日TTL。緊急候補・YouTube・専用資料API・検索OFFには適用しない。調査の起点も参照へ残し、公式ニュース込みの3参照以内を守る。新たな周期・常駐監視・一律検索ONは追加しない。元の強い資料のpreflight待ちは維持し、補足対象だけpolicy versionで旧判定と区別する。

緊急候補の初回と再試行は区別する。日中は候補の直近試行以降にNORMAL_ROTATION.updatedAtが進んでいなければ、再試行だけを保留して通常担当へ回す。夜間2〜8時は通常生成が休止するため、従来の緊急再試行を維持。定時の降灰予報は噴火を仮定する定期情報であり、そこに記載された現行レベルだけで新規重大事象にしない。噴火速報・新規の重大情報の優先は保持する。

### ISS-013 ローカル状態信号の準備（2026-11-26・未稼働）

Python runnerに明示指定時だけ別ファイルへ状態を書く `--status-path` を準備した。通常実行・既存LaunchAgent・NotesSync.appには接続していない。固定状態と時刻のみで、古い `lastReconcile` は障害判定に使わない。Macログイン・稼働期待の観測とネイティブヘルパーの失敗信号は未統合。実運用の起動・置換は今回実施していない。仕様と制約は `sessions/2026-11-26-notes-sync-status-signal.md`。


### ISS-013 実同期の照合結果（2026-11-26）

既存専用ヘルパーの正常終了と、Mac用OAuthによる通常reconcileの実AWS接続を確認した。Mac87件・AWS87件の本文hashが全件一致、更新0・参照解除0。現用設定・LaunchAgent・notes-state.jsonは保持。一時状態で省略を避けた照合であり、恒久監視への接続・変更時PUT・再起動後の定期動作は未確認。詳細は`sessions/2026-11-26-notes-sync-status-signal.md`。
