# iPhoneのAIレター受信箱を簡素化

- 判定MATCH。Git root、CURRENT、用語、CODEMAP、TESTINGと既存のレター画面・設定・通知導線・保存model・関連UIテストを確認。既存の未コミット変更を保持。
- 受信箱は件名相当の見出しと未読の点だけを表示。アイコン・差出人・日時・説明を削除。専用titleは保存modelにないため既存matchReasonを見出しとして継続利用し、保存形式を変更しない。
- 受信切替・通知許可・説明・状態表示を「設定 → AIレター設定」、関心サマリーを設定の独立項目へ移動。本文表示、既読化、通知指定レターへの遷移と更新を保持。
- 既存UIテストを新導線・未読／既読値・一覧での設定非表示に合わせて更新。Swift frontend parse、対象diff --check成功。UIテスト実行・画面目視は未実施。
- sandbox内のbuildは既存キャッシュへのアクセス制限で失敗し、許可されたxcodebuildで指定既存Simulator向けbuild成功。ログ: /private/tmp/secondbrain-letter-inbox-build.log。
- XCTest未実行。テスト端末作成0／削除0、XCTestDevices残容量12KB。既存Simulatorデータの削除なし。実機配布なし。
