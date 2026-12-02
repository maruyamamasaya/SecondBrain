# iPhoneホーム上部の本人アイコンを削除

- 判定MATCH。Git root、CURRENT、AGENTS、CODEMAP、TESTINGと既存プロフィール導線を確認。
- TimelineViewのホーム左上の本人アイコンボタン、専用sheet、未使用になるStateを削除。プロフィールタブの編集・切り替え導線と投稿者アイコンは維持。
- 指定既存iPhone 17e／iOS26.5を確認し、UDID指定のxcodebuild build成功。対象Swiftのdiff --check成功。初回sandbox内buildは環境アクセス制限で失敗し、許可された実行で成功。
- XCTest未実行、テスト端末作成0／削除0、XCTestDevices残容量12KB。既存Simulatorデータ削除なし。
- 実機導入・実画面確認は未実施。

## Vesperaへ反映

- 接続済みVespera（iPhone17e／00008150-000C54280E33401C）を確認。既存DerivedData `/tmp/secondbrain-reply-derived`と既存署名で実機build成功。ログ `/private/tmp/secondbrain-remove-home-avatar-device-build.log`。
- `com.example.AiTextApp`へ上書き導入・引数なし通常起動成功。既存アプリの削除・データ初期化なし。実画面の目視確認は未実施。
- 今回もXCTest未実行、テスト端末作成0／削除0。XCTestDevicesは未使用（直前確認12KB）。

## ホーム先頭の本人表示の削除・再導入

- 前回は左上の切り替えボタンのみを削除し、一覧先頭の本人アイコン・表示名・@ID行が残っていた。ユーザー指摘により対象を訂正し、この行全体を削除。
- 実機build成功後、一時停止の指示で導入前に停止。再開指示を受け、Vesperaへ上書き導入・通常起動成功。
- iPhoneミラーリングで実際のホームを目視確認。タイトル直下にAIの投稿一覧が表示され、独立した本人アイコン・名前・@IDの先頭行がないことを確認。投稿者アイコンは維持。
- 既存データ初期化なし。XCTest未実行、テスト端末作成0／削除0、XCTestDevices12KB。
