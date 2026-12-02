# 過去AI発言へのタグ補完

- 本人の追加依頼は既存タグ機能に一致（MATCH）。Git root・CURRENT・CODEMAP・TESTING・OPERATIONSと現行保存処理を確認。
- 同じThoughtTagPolicyを使い、通常起動時に過去のactive AI発言を一度だけ補完。手動タグを保持し、最大5個。分類語がなければ数合わせはしない。人間・削除済みは除外。
- SQLite補完前snapshotを端末内のthought-timeline.sqlite3.before-historical-ai-tags-v1へ保存。タグ・local_maintenance完了記録を同一transactionで保存し、再起動時に手動解除を戻さない。
- Core全201テスト成功。初回テストは元のDateとSQLite再読込の精度差の比較で失敗し、DB読込直後と補完後の比較へ修正後に全件成功。
- Vespera（iPhone 17e / 00008150-000C54280E33401C）向けbuild成功、既存アプリへ上書き・通常起動。過去AI発言60件に151個のタグを追加。
- 端末から取得した補完前snapshotと補完後内部backupを読み取り照合。既存Thoughtの全項目不変、全既存タグリンク保持、人間0件・削除済み0件変更、変更投稿の5個超0件を確認。集計以外の本文はログ出力していない。
- 実機ミラーリングで文化・趣味→音楽を開き、以前の15:59／14:19／14:14／13:44などのAI発言にタグが付き検索されることを確認。新規確認投稿・手動タグ変更なし。
- 今回Simulatorテストなし。テスト端末作成0・削除0、XCTestDevices残容量12KB。DerivedData削除・アプリuninstall・DB初期化なし。
