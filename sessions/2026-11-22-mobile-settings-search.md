# iPhoneの設定統合・検索ページ

- 判定MATCH。Git root、CURRENT、AGENTS、TERMINOLOGY、CODEMAP、TESTING、既存のタブ・プロフィール・検索・フィルターと関連UIテストを確認。既存の未コミット変更を保持。
- 下部のAI機能タブを右端の設定へ変更。既存AI導線とプロフィール内の外観・通知・共有・バックアップ・エラーログを同じFormへ統合。プロフィールの設定sheet・歯車を削除。
- ホームの振り返りボタンを削除し、設定の「旧機能 → 振り返り」へ移動。InsightsContentViewと下位の生成・保存機能を維持。
- ホームの常設検索欄と投稿者／返信フィルターを、虫眼鏡から開く専用ページへ移動。同じ一覧・詳細・追加読込・エラー・再試行を再利用。本文検索結果にも投稿者と返信条件を適用。ホームは検索状態と分離。
- UIテストの導線を更新し、設定の右端配置・ホームの旧導線非表示・専用検索ページ・旧機能へのアクセスを確認するケースを追加。XCUITest実行は未実施。swiftc frontend parse成功。
- 指定既存iPhone 17e／iOS26.5を確認。UDID指定の最終xcodebuild build成功。初回sandbox内実行はCoreSimulatorアクセス制限があり、許可された実行で検証。対象ファイルのdiff --check成功。
- XCTest未実行、テスト端末作成0／削除0、XCTestDevices残容量12KB。既存Simulatorデータの削除なし。実機導入・画面操作確認は未実施。

## 実機デプロイ

- 接続済みVespera（iPhone17e）へ既存署名・DerivedDataでbuild成功、既存アプリへ上書き導入、通常起動成功。ログ `/private/tmp/secondbrain-mobile-latest-device-build.log`。データ初期化なし。
- 本人アイコン削除も含む最新版。ミラーリングは「iPhoneが使用されました／接続するにはiPhoneをロックしてください」と表示され、ホームの目視確認は未完了。
- XCTest未実行。テスト端末作成0／削除0。XCTestDevices未使用（直前記録12KB）。
