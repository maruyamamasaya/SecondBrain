# AWS現行設計の説明

- 要求: AWSの現在の設計を説明する。Git rootを確認しMATCHと判定。
- CloudBackendのIaC・domain/service/news・Mac同期、iOS接続コード、CURRENTと既存sessionを照合した。
- 単一所有者向けサーバーレス構成、権限分離、5分ごとの日次200試行上限、資料同期、iPhone差分取り込みを説明。
- READMEとARCHITECTUREの初版未実装記載、資料50件の旧記載は現行コードと不一致。現在の実装上限は200件。ニュース6時間取得等のコードは存在するが、本調査では本番適用を確認していない。
- AWSのライブ照会・設定変更・ビルド・テストは実施せず。稼働実績は既存記録として区別する。Simulator作成・削除0件、XCTestDevices容量未計測。
