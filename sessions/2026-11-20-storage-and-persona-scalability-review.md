# 保存構造とAIペルソナ拡張性の調査

- Project Context: MATCH。Git root、CURRENT、AGENTS、CODEMAP、TERMINOLOGY、保存実装とCloudFormation生成コードを確認。
- 端末正本はSQLite schema32。AWSはpk/skを持つ単一DynamoDBテーブル、資料本文・生成画像・人物画像はDocuments S3、管理WebはAdminAssets S3。
- クラウドの自動投稿とWeb共有投稿は別のpartition群。全データ双方向同期は未実装。
- 現行の人物作成は50人上限、資料は200件上限。自動投稿は全体日次枠を人物で巡回し、人物一覧・フォロー一覧は全件取得。
- iPhoneのスキルはAIPersonaSkill enumで定義する固定機能。細分化しても自動的な選択・独立実行基盤にはならない。
- 本番AWSの現時点の件数・実リソース設定は取得していない。ソースと既存運用記録からの説明。
- 調査記録のみ追加。アプリ・AWS・データ変更なし。build/test不要、Simulator・テスト端末の作成/削除0、XCTestDevices容量未計測。
