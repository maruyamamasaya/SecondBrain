# 起動時DB準備と初期タイムラインの背景化

- Project Context: MATCH。通常起動のrestore／DB初期化・整合検査・初期表示取得を背景化し、既存の未コミット変更を維持した。
- 通常のApp initでは軽いThoughtStoreだけを作成。共有する1つのdetached startupTaskでpending restore→Repository生成（migration／旧JSON移行／health check／基準backup）→既存のAIタグbackfill→初期50件・投稿者／タグ／返信先／写真有無・人物／設定・振り返り等をStartupSnapshotへ取得し、MainActorで一括反映してreadyにする。
- Rootはready前にMainTabViewを生成せず、準備表示と失敗時のデータ保全案内・明示再試行を提供。タブtask・通知route・投稿・同期・生成、Background App Refreshをreadyで制御。scene／画面taskの取消でrestore／migrationを途中取消しせず、起動要求の重複で別のrestore／openを開始しない。
- 旧GitHub派生cacheの初期化／manifest読込も共有する背景Taskに移動。外部backup先のbookmark解決・security scope内の書込可否確認も背景化。注入済みの隔離UI fixtureは同期setupを維持し、通常起動の性能確認とは区別する。
- 復元保全: markerの有無にかかわらず既存.rollbackファイルを自動削除せず停止。退避metadataを読めない状態も不在と扱わず、DBを新規作成しない。元DBの退避失敗で正本を消さない。確定前失敗は候補をpendingへ戻しDB／WAL／SHMを戻す。marker除去後の掃除失敗では設置済みDBを巻き戻さない。詳細はdecisions/0021-background-database-startup.md。
- 追加Core試験で背景起動、restoreが初回表示取得より先であること、新規／再open、旧JSON、正本／候補破損、退避残留、元DB／journal移動失敗、確定前失敗の候補保持と再試行、確定後掃除失敗、退避metadataの読込不能を検証。
- 作業中にschema v31（workspace）／v32（人物同期）の並行追加があった。古いschema fixtureに後発tableが残った失敗と固定version期待値を現行実装に合わせて補正。起動ファイルのXcode target登録も並行反映で重複したため1件へ整理。未定義になっていた同期表示変数は実際の取得件数を使う表示に修正した。
- 最終検証: 既検証の遅延RollingBackupTestsを除くCore回帰254件成功。指定Simulator UDID向けアプリ全体build・git diff --check成功。既存/tmp/secondbrain-reply-derivedを再利用。
- 実機の準備中断・scene重複・ロック／容量不足・失敗／再試行・通知・冷起動時間と初回スクロールはQUALITY_BACKLOG.mdのPERF-QA-10へ集約。実機への導入・起動・操作、AI通信・AWS書込、デプロイは未実施。
- テスト端末作成・削除0件。XCTestDevices残容量12K。既存端末データの変更・初期化なし。
