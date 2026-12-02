# iPhoneのフォロー中フィルターと複合検索

- SecondBrainの既存AI一覧改善・実機反映としてMATCH。Git root／CURRENT／関連コード／検証・配布手順を確認し、既存作業を保持。
- AI一覧に「フォロー中だけ表示」を追加。名前・ジャンル文字検索、得意ジャンル選択とAND条件で絞り込む。CloudConnectionを直接監視し、確認済みフォロー変更を即時反映する。
- 画面外でフォロー状態未取得のAIも確認する。一覧表示時の取得はスイッチ変更とは独立し、素早いオン／オフで取得を中断しない。確認中／未接続／一部取得失敗を区別。未確認を未フォローと確定しない。
- 初版の同時3件取得は実機でAPI Gatewayの毎秒5件／burst20制限に到達し、部分結果になった。最終版は350ms間隔の順次取得、429時1秒待機・最大2回再試行へ修正。既存API・インフラ制限は変更なし。
- 既存DerivedData `/tmp/secondbrain-reply-derived`・署名でVespera（iPhone17e／00008150-000C54280E33401C）向け最終build成功。ログ：`/tmp/secondbrain-follow-filter-device-build.log`。
- `com.example.AiTextApp`へ最終版を上書き導入し通常起動成功。データ初期化・uninstallなし。
- iPhoneミラーリングで全62人→フォロー中55人、検索「AI」＋VTuber＋フォロー中で琥珀ねいろ1人、検索／ジャンル／スイッチ解除で62人への復帰を確認。最終版は取得完了後にエラー表示なし。フォロー状態・AI設定は変更せず終了。
- UIと既存APIの読み取り変更のため新規XCTestは追加せず実機build・実画面で検証。Simulator／XCTest実行なし。テスト端末作成0／削除0、XCTestDevices残12KB。
