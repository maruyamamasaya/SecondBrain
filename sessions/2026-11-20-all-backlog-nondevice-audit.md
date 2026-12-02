# 課題表全項目の実機不要チェック

## 対象と結果

ユーザーの「課題表全部を見て、実機なしで問題ないか確認」に対応。Git root確認後、CURRENT／QUALITY_BACKLOG全文、CODEMAP／TESTING／OPERATIONS、関連コード・テスト・配布記録と照合した。厳密なID境界で71 IDを抽出し、課題表末尾の判定表が全IDを一度ずつ扱うことをスクリプトで検査。最初の緩い正規表現はPERF-QA-06からQA-06を重複抽出して72となったが、境界を修正した71を正とする。

- Swift全264テスト／34 suites成功。RollingBackupTestsの遅延試験も含む。ログ `/private/tmp/secondbrain-all-issues-core.log`。
- Python全169件成功。最初の標準pythonはboto3未導入で失敗したため、既存指定venv `/private/tmp/secondbrain-cloud-venv` で再実行。ログ `/private/tmp/secondbrain-all-issues-backend.log`。
- Node全43件成功。ログ `/private/tmp/secondbrain-all-issues-web.log`。
- CloudBackend/scripts/build.pyで配布物を生成、cfn-lint成功。ログ `/private/tmp/secondbrain-all-issues-build.log`、`/private/tmp/secondbrain-all-issues-iac.log`。AWSへuploadしていない。
- Xcodeは既存iPhone 17e／iOS 26.5／EB3A49ED-6553-4D7E-B933-387951643EAB、並列test無効。検索から詳細、写真4枚の拡大と終了、最大文字サイズ、AI投稿後のホームとプロフィール位置保持の4件成功（アプリbuild含む）。ログ `/private/tmp/secondbrain-all-issues-ui.log`。

## 本番読み取りで確認した残件

CloudFormation／Lambda get_function／参照S3 artifactのみ取得。AWS CLIの既存認証をプロセス内で使用し秘密値はログ・文書に出さない。最初のboto3認証はCRT依存不足で開始できず、既存CLI認証へ切替。データ・フォロー・設定・配布を変更していない。

- Stack UPDATE_COMPLETE、API／WorkerともLastUpdateStatus Successful、取得ZIPとLambda CodeSha256は一致。
- APIのlive ZIPはCloudFormationのApiCodeKey参照ZIPとhash不一致。WorkerはCodeKeyと一致。OPS-01を未解決の運用残件として記録。
- live APIのservice.pyにはencode_ai_requestを含む。live Workerのdomain.pyには同実装がない。ローカルには実装があり、API-01のWorker配布残件を確認。AIへ上限超過入力を送って試験したものではない。
- ログ `/private/tmp/secondbrain-all-issues-live.log`。有料AI生成・Web検索・人物登録／削除は行っていない。

## 文書と保留

UI-01の現行5タブ、UI-06のクラウド運用と端末互換設定の区別、45人の過去実績と49人の現在登録記録、1000AI目標と現行50制限を区別して説明を更新。設計未実装のACCOUNT-01、ブラウザ限定反応のSYNC-01、SCALE-01、削除／休止のADMIN-09を正常実装として完了にしない。実機の性能・VoiceOver・実iCloud・通知・容量不足／破損／中断等は課題表のキューを維持する。

テスト成功は対象の回帰であり、全71件の完了・全画面全状態の保証ではない。Simulatorのデータは初期化していない。XCTestDevicesは前後12KB、新規UUIDフォルダ0／削除0。git diff --checkとproject.pbxprojのplutilを確認する。
