# 課題表88件の再確認（2026-11-22）

## 範囲と判定

依頼「テストは後回し、課題表の全部を確認」に対する静的調査。SecondBrainの品質課題でMATCH。Git root、CURRENT、AGENTS、TERMINOLOGY、CODEMAP、TESTING、OPERATIONS、課題表・関連実装・既存の検証／配布記録を照合した。固有IDは88件（複合表記WEB-UI-01・02は個別IDに含め、重複行は数えない）。下表は88件すべての今回の照合結果であり、88件の解決・実行検証の完了ではない。

テスト・build・lint・構文検査・ブラウザ操作・Simulator／実機操作・AWS照会・有料生成・配布は今回実施しない。既存成功記録は過去の証拠としてのみ参照し、最新ツリーの成功へ読み替えない。多数の既存変更を保持し、実装コードは変更しない。

## 現行記述で注意する点

- 人物上限はローカル実装96人、最新本番登録記録65人。50／64／一時100人や45／49人の確認は当時の条件。1000人対応は未完了。最新コードの上限関連テストはMAX_PERSONAS参照へ修正された箇所があるが、今回は実行していないため以前のbackend3失敗を成功へ変更しない。
- iPhoneの現行5タブはホーム・AIレター・AIブログ・プロフィール・設定。検索は専用ページ、振り返りは設定内の旧機能。旧AI機能タブを前提とした課題・CODEMAPは現行入口として使わない。
- WEB-UI-01〜07の「未配布」は実装当時の記録。後続の01／02・資料階層・読書画面・通知等の配布記録があり、全7件を一括で未実装／本番完了にしない。08〜13は後続の本番修正記録あり。今回は配信物を取得していないため現在の全hash一致は未確認。
- IOS-QA-06の対象2テストは11/22の一括記録で成功。07／08を含むアプリのbuild成功記録もあるが、目次操作や全エラー状態が成功した記録ではない。各変更の実機配布はbinary単位の照合が必要。
- OPS-01の当初のartifact参照更新には後続の対応記録がある。API-01のWorker入力予算は今回の本番再照合をしておらず、別機能の正式配布だけで解決としない。
- MEMORY-01のコードは関連文字列優先・同点更新順。記憶画面の「更新順で最大12件」という説明は実装を十分表していない。今回アプリ文言の修正はしない。
- 11/22既存一括記録のUI10失敗とbackend3失敗は、後続修正で全件解消したとは確認できない。導線追従と不具合を次回テストで切り分ける。

## ID別の照合結果

コードの短縮パスはAiTextApp/App、ThoughtCore、CloudBackend/src、CloudBackend/adminを参照。実機／異常系の完了条件はQUALITY_BACKLOGの元欄も保持する。

| ID | 今回の判定 | 実装・記録の根拠 | 残る作業・未確認 |
| --- | --- | --- | --- |
| ACCOUNT-01 | 一部実装・設計残 | service.py authorize、UserProfileStorage.swift。所有者subject限定とプロフィール別保存 | 複数ログイン・共有権限・操作者監査は未実装。既存プロフィール往復の実機確認も残る |
| ADMIN-01 | 表示編集実装あり | admin/app.js人物フォーム、domain.py人物設定 | 改名・revision競合・iPhone表示の継続確認 |
| ADMIN-02 | 稼働状態・履歴の実装あり | admin/app.js稼働／実行表示。11/22統計統合記録 | 取得範囲、失敗と見送り、0件・通信失敗の操作確認 |
| ADMIN-03 | 稼働状態・履歴の実装あり | admin/app.js稼働／実行表示。11/22統計統合記録 | 取得範囲、失敗と見送り、0件・通信失敗の操作確認 |
| ADMIN-04 | 画像設定・投稿詳細の実装あり | service.py管理API、admin/app.js画像設定／投稿詳細 | 権限・他設定保持・画像失敗・過去snapshotの確認 |
| ADMIN-05 | 画像設定・投稿詳細の実装あり | service.py管理API、admin/app.js画像設定／投稿詳細 | 権限・他設定保持・画像失敗・過去snapshotの確認 |
| ADMIN-06 | 資料対応関係・検索・詳細の実装あり | app.js renderDocumentRow、資料許可検索、フォルダ描画 | 資料本文プレビューは別候補。参照許可と実利用履歴を区別 |
| ADMIN-07 | JSON引継ぎ実装あり | persona_backup.py、test_persona_backup.py、MAX_PERSONAS参照 | 最新96人境界・原子復元・競合の再実行は延期 |
| ADMIN-08 | 費用・予算実装あり・運用残 | monthly_budget.pyと11/22費用監査記録、統計統合 | 直近記録は50USD制限OFF。端末直接生成・AWS費用は別。今回の本番値は未取得 |
| ADMIN-09 | 設計・運用改善残 | service.py人物削除と課題表の削除境界 | 投稿・履歴・フォローの連鎖削除やiPhone自動削除は未対応。実データで削除しない |
| API-01 | ローカル実装あり・Worker配布確認残 | domain.py encode_ai_requestとservice.py呼出し、ReviewSummary.swift用途別上限 | 11/20 Worker未配布の記録を今回解消扱いにしない。11/22の別機能配布だけでは入力予算の配布証明にならない |
| CORE-01 | 整合保存実装あり | ExternalBrain.swift replaceはchunkとfileStampを同一transactionで保存 | 実iCloudの中断・変更後読込失敗・削除は確認待ち |
| CORE-02 | 出典・日次台帳の原子保存あり | SQLiteThoughtRepository.swift saveGeneratedNews内で日次20件と出典登録・投稿保存 | 端末旧ニュースは通常停止。配布binaryとの一致・中断確認は未実施 |
| CORE-03 | 準備共有実装あり | ThoughtStore.swift prepare/publishの手動・自動返信呼出し | AI同士会話は別経路。各経路の実操作は延期 |
| CORE-04 | 出典・日次台帳の原子保存あり | SQLiteThoughtRepository.swift saveGeneratedNews内で日次20件と出典登録・投稿保存 | 端末旧ニュースは通常停止。配布binaryとの一致・中断確認は未実施 |
| DOC-01 | 現行と過去の記述混在を確認 | 現行MAX_PERSONAS=96、最新登録記録65人、MainTabViewは設定を含む5タブ | 今回の入口と全ID表で訂正。過去45/49人の実績は保持。CODEMAP等の広範な説明更新は残る |
| IOS-QA-01 | フォローの実機残件 | CloudSettingsView共通ボタン、TimelineView AI一覧 | 大きい文字・VoiceOver・取得失敗と再取得。変更前フォローへ戻す |
| IOS-QA-02 | 人物同期の実機残件 | CloudConnectionと最新65人登録記録 | 45人当時の画像一致を65人成功へ拡張しない。追加人物の同期／画像／プロフィール／フォロー |
| IOS-QA-03 | 送信予算表示の実機残件 | AIInputBudgetNotice.swift、ReviewSummary.swift予算境界 | 超過・要約・日本語エラー・実通信との区別 |
| IOS-QA-04 | 資料7状態の実機残件 | LocalKnowledgeLibrary.swiftと資料状態のCore／UI境界 | 実iCloudの7状態、許可範囲と送信内容の一致 |
| IOS-QA-05 | 関連記憶の実機残件 | MEMORY-01とPersonalMemoryRetrievalTests.swift | 13件以上の隔離fixture・別AI／未承認除外・出所 |
| IOS-QA-06 | 受信箱簡素化あり・過去の対象2件成功記録 | TimelineView.swift matchReason/未読点、11/22一括テスト記録 | 旧「未実行」から更新。空・更新中・大きい文字・VoiceOverと実機は残る |
| IOS-QA-07 | ブログ説明削除あり・過去build記録あり | AIBlogView.swift、11/22一括テストのbuild成功記録 | 空・未ログイン・失敗・ページング・実機配布版との一致は未確認 |
| IOS-QA-08 | 閲覧時目次実装あり | AIBlogView.swift heading加工、目次／戻るリンク、JavaScript無効 | h2/h3・重複／日本語／絵文字／escape・見出しなし・44pt・VoiceOver。過去build成功は目次操作の成功ではない |
| MAINT-01 | 一部分離・保守残 | ThoughtStore.swift 3689行、TimelineView.swift 5192行。AIBlogView/AIInputBudgetNotice分離 | 大規模ファイルの段階的分割は残る。行数だけを不具合と判定しない |
| MAINT-02 | 共通反映あり・互換経路残 | ThoughtStore.swift refreshAfterSavedThoughtの複数呼出し | 旧ニュース等の経路と保存済み／表示失敗の確認を継続 |
| MAINT-03 | 文書整理は一部・残る | OPERATIONS通常／互換経路表、CURRENTと日付別session | 過去記録全件の再検証は未実施。現行説明にも旧導線が残るため完全整合とはしない |
| MEMORY-01 | 関連取得実装あり | ExternalBrain.swift selected/contextは承認・共有・時点の絞込後に文字列一致優先 | 13件以上の実画面確認はIOS-QA-05。TimelineViewの「更新順で最大12件」説明は関連度優先の実装を十分表していない |
| OPS-01 | 過去の不整合対応記録あり・最新本番未照合 | scripts/deploy.pyはAPI/Worker別artifact、infra/template.pyはApiCodeKey対応。11/20プロフィール配布・11/22 YouTube配布記録 | 当初の参照更新は対応記録あり。今回AWSに接続していないため最新の全差分とhash一致は未確認 |
| PERF-01 | 検索間引き・背景取得あり | ThoughtStore.swift fetchSearchPageは250ms、上限付きquery、取消判定、metadata取得 | 大量データと検索詳細のUI失敗切分け・実機計測 |
| PERF-02 | 背景ページ取得あり | ThoughtStore.swift refreshHomeTimeline/追加取得とTask.detached | 保存・検索・同期競合の実機確認 |
| PERF-03 | 写真一括情報・キャッシュあり | TimelineView.swift写真縮小・NSCache 48MiB、ThoughtStore metadata | 写真ページングの既存UI失敗切分けと実機フレーム計測 |
| PERF-04 | 返信先一括取得あり | ThoughtStore.swift timelineMetadata、SQLiteのID一括取得 | 削除済み返信先・検索・追加読込はPERF-QA-01 |
| PERF-05 | 下書きのみ検索あり | TimelineView.swift loadKnowledge(draftsOnly:true)、ThoughtStore.swift | 検索確定・編集後集計はPERF-QA-02 |
| PERF-06 | 背景保存・共通反映あり | ThoughtStore.swift保存処理のTask.detachedとrefreshAfterSavedThought | 入力保持・二重操作・保存のみ再試行はPERF-QA-07〜09 |
| PERF-07 | 出典背景取得あり | ThoughtStore.swift背景metadataとTimelineView.swift出典task | 取消・会話移動・画像との競合確認 |
| PERF-08 | 背景同期実装の記録・コードあり | CloudConnection.swift、ThoughtStore.swift同期境界 | 中断・cursor・画像失敗・負荷はPERF-QA-06、backupは03 |
| PERF-QA-01 | 一括取得の実機残件 | PERF-04の実装と過去通常系記録 | 削除済み返信先・追加読込・写真の組合せ |
| PERF-QA-02 | 検索の実機残件 | PERF-05と下書き専用検索 | 0件・検索確定・編集復帰後の集計 |
| PERF-QA-03 | backup集約の実機残件 | SQLiteThoughtRepositoryのrolling backup、RollingBackupTests.swift、Decision0020 | 固定5秒窓・flush・2世代・ロック／容量不足／中断・発熱実測 |
| PERF-QA-04 | 閲覧保存の実機残件 | recordHumanViewは120ms集約・背景保存・30秒重複抑止・件数max反映 | 同期競合・低速／高速操作・書込量とフレーム計測 |
| PERF-QA-05 | タグの実機残件 | ThoughtStore metadata一括取得、タグ別背景取得 | 50件超・追加解除競合・画面終了／切替時の古い結果 |
| PERF-QA-06 | 同期の実機残件 | PERF-08とCloudPersonaSyncTests/CloudPostTests | 中断復帰・cursor・画像hash不一致・取得中削除・件数保持 |
| PERF-QA-07 | 手動保存の実機残件 | ThoughtStore.swift人間投稿／写真／記憶の背景保存 | 連打・終了抑止・失敗入力保持・commit後の表示失敗 |
| PERF-QA-08 | AI準備・保存の実機残件 | ThoughtStore.swift prepare/publish分離と背景取得 | 取消・保存だけ再試行・通知・ページ維持・同期競合 |
| PERF-QA-09 | 次週プランの実機残件 | ThoughtStore.swiftとWeeklyReviewView.swiftの確定処理 | 編集→確定→再表示・二重保存／終了抑止・別週分離 |
| PERF-QA-10 | 起動／復元の実機残件 | ThoughtDatabaseStartup.open、ThoughtStore.prepare、RestoreCoordinatorの退避・確定境界 | scene競合・容量不足・破損・強制終了は隔離fixtureで後日。正本を初期化しない |
| PERF-QA-11 | ナレッジ・初期読込の実機残件 | ThoughtStore.swift背景保存・品質／昇格、日次／週間等の読込 | remote成功/local失敗・再試行・期間競合・通知・性能計測 |
| PERSONA-HEADER-QA-01 | ヘッダー実装・保存済み記録あり | persona_headers.py条件付きtransaction、service.py管理route、deploy.py rglob | 62人保存当時と現行65人を区別。権限・原子性・競合・解除・iPhoneの継続確認。旧起動エラーは新旧配信混在の記録あり、今回再現未確認 |
| QA-01 | 隔離複合回帰の既存記録あり | WorkspaceRestoreIntegrationTests.swiftと11/20・11/22結果記録 | 今回未実行。実Files/iCloud/API/写真表示と復元の組合せは残る |
| QA-02 | 文書整理は一部・残る | OPERATIONS通常／互換経路表、CURRENTと日付別session | 過去記録全件の再検証は未実施。現行説明にも旧導線が残るため完全整合とはしない |
| QA-03 | 性能実測待ち | 写真キャッシュ・背景処理と過去Simulator計測記録 | 実機フレーム・メインスレッド・発熱の解消は未判定 |
| SCALE-01 | 一部基盤実装・規模拡大未完了 | domain.py MAX_PERSONAS=96。YouTube追加記録とbackupの定数参照を確認 | 旧50人・一時100人の記録と区別。1000人対応、初回同期・Worker全件読取・負荷実測は未完了 |
| SYNC-01 | 制約あり | admin/workspace.js saveInteractionsはlocalStorage | いいね・ブックマーク・閲覧の端末間同期は未実装 |
| SYNC-QA-01 | 差分同期実装・復旧確認残 | CloudConnection.swift/CloudPost.swiftと既存同期記録 | 1人変更・途中終了・画像再取得・旧JSON・旧S3画像の削除運用 |
| UI-01 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。現行5タブはホーム／AIレター／AIブログ／プロフィール／設定。旧AI機能タブ説明を訂正 | 新導線・履歴の実機確認 |
| UI-02 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。TimelineView.refreshの最低表示2300msを確認 | 実機の時間計測 |
| UI-03 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。絞込後の空表示でも追加取得を持つ一覧を確認 | 対象人物が初回ページにない実データ |
| UI-04 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。fetchSearchPageで本文とmetadataを背景取得 | 11/22検索詳細UI失敗の切分け |
| UI-05 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。右端設定へAI・一般設定を集約 | 旧設定導線のUIテスト追従と実機 |
| UI-06 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。通常cloudPostingModeと旧端末生成を区別 | iPhone閲覧・管理Web編集・フォロー失敗確認 |
| UI-07 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。接続の保存状態と確認結果を分ける表示あり | 実API認証成功／失敗の確認 |
| UI-08 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。参照資料の検索状態と許可範囲境界あり | IOS-QA-04の実iCloud7状態 |
| UI-09 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。生成前の送信先と通常OpenAI経路あり | 日記／下書きの実画面 |
| UI-10 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。旧編集は詳細折りたたみ、通常編集は管理Web | 互換UIテスト成功を現行導線の成功にしない |
| UI-11 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。設定内に日常操作とAI設定を配置 | 新設定導線と旧手動返信確認の実操作 |
| UI-12 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。専用検索画面で投稿者／返信条件を合成 | VoiceOver・条件状態・旧導線UI失敗の切分け |
| UI-13 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。主要投稿操作の日本語表示あり | 旧画面・内部状態の残存文言 |
| UI-14 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。Knowledge reviewの日本語操作あり | 全状態・エラー・昇格の実画面 |
| UI-15 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。送信先／予算／資料を要約し全文は展開 | 送信前画面・重複本文・大きい文字 |
| UI-16 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。接続設定の課金・技術情報は折りたたみ | 旧API設定UI失敗の追従確認 |
| UI-17 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。振り返りは設定→旧機能へ移動 | 起動／復帰で割込なしと未作成期間への到達 |
| UI-18 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。共有は写真なし、完全backupはSQLite全体と明記 | 復元確認と実Files復元の実操作 |
| UI-19 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。タブ別NavigationStackとホームへの移動を確認 | 最新構成の位置保持・他の遷移組合せ |
| UI-20 | 実装照合・残条件あり | TimelineView.swift / CloudSettingsView.swift。TERMINOLOGYと主要画面を照合、旧説明は残る | 全画面・空／失敗状態・VoiceOverの目視 |
| WEB-UI-01 | ローカル実装あり・配布記録は項目別 | app.js runFrom/operation scopeで局所停止・disabled復元 | 低速・二重保存・無関係な操作 |
| WEB-UI-02 | ローカル実装あり・配布記録は項目別 | app.js入力snapshot・dismiss保護・dialogをbodyへ移動 | 閉じる／Esc／別AI／遷移の入力保持 |
| WEB-UI-03 | ローカル実装あり・配布記録は項目別 | renderDocumentRowの要約＋details、フォルダ開閉保持 | 長いパス・検索解除後の開閉・本番配布範囲 |
| WEB-UI-04 | ローカル実装あり・配布記録は項目別 | documentImportPlanで明示確認後取込・部分再試行 | 結果不明・競合・成功済み再送なしの本番確認 |
| WEB-UI-05 | ローカル実装あり・配布記録は項目別 | renderPublicFeedsの検索・失敗／stale絞込・表示件数 | 本番の通常／0件／期限切れ操作 |
| WEB-UI-06 | ローカル実装あり・配布記録は項目別 | style.css stream-actionsの折返し・44px操作領域 | 200%・長い件数・キーボード |
| WEB-UI-07 | ローカル実装あり・配布記録は項目別 | app.js局所通知、workspace.js投稿近傍の結果 | 読み上げ重複・保存済み／再読込失敗の視認性 |
| WEB-UI-08 | ローカル実装あり・配布記録は項目別 | workspace.js retryFeedAppendで失敗時の取得方式保持 | 初回／更新／追加それぞれの切断復帰 |
| WEB-UI-09 | ローカル実装あり・配布記録は項目別 | user-profiles.js loadVersionと編集中のremember抑止 | 順序逆転・保存後の古い応答・画像 |
| WEB-UI-10 | ローカル実装あり・配布記録は項目別 | AIとプロフィールのbeforeunload・処理中保護 | 実標準離脱確認・Safari／モバイルの制約 |
| WEB-UI-11 | ローカル実装あり・配布記録は項目別 | workspace-modes.jsと読書画面の詳細URL／履歴 | 初回ページ外・詳細不存在・位置・既読再試行 |
| WEB-UI-12 | ローカル実装あり・配布記録は項目別 | app.js workspace-load-retryで初回失敗の再試行 | 401/429/offlineからの復帰 |
| WEB-UI-13 | ローカル実装あり・配布記録は項目別 | workspace.js任意要素対応・入力構成互換と配布修正記録 | CDN更新時の新旧混在・旧タブ。renderRoute/createFollowButtonのexportは現行コードに存在 |

## 次回の確認順

1. 既存一括テストの失敗を最新仕様と照合して切分け（検索詳細・写真ページング・保存済み投稿・旧設定／タブ導線・人数境界）。
2. 起動／復元・保存中断・保存後表示失敗・同期競合を隔離データで確認（PERF-QA-03／06〜11、QA-01）。
3. 資料7状態・関連記憶13件・フォロー失敗再取得、レター／ブログ／ヘッダー、大きい文字・VoiceOverを指定端末でまとめて確認。
4. AWSの最新配布物とIaC参照・入力予算を読み取り照合してOPS-01／API-01の現在地を確定。

## 作業記録

変更は課題表の最新入口・本記録・CURRENTの確認記録のみ。テスト端末作成0／削除0。XCTestDevicesは未使用・容量未計測。既存データ・DerivedDataの削除なし。commit／push／配布なし。
