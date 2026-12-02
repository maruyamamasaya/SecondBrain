# iPhoneのAI一覧を直接プロフィール・フォローへ

- 既存SecondBrainのAI一覧改善・実機反映としてMATCH。Git root・CURRENT・関連View・既存フォロー操作・配布記録を確認。既存作業を保持。
- `AIPersonaManagementView`のDisclosureGroupを撤去。名前・アイコンのNavigationLinkをプロフィールへ直結し、既存CloudPersonaFollowButtonをその下へ常時表示。フォローbuttonとプロフィール導線を別要素にし、アクセシビリティ名・識別子を付与。
- ジャンルPicker／タグ／検索、サーバー設定確認入口は保持。フォローの認証・確認済み状態共有・通信失敗時の保持は既存実装を利用。
- 接続済みVespera（iPhone17e／00008150-000C54280E33401C）と指定Simulatorの存在を確認。既存DerivedData `/tmp/secondbrain-reply-derived`、既存署名で実機build成功。ログ：`/tmp/secondbrain-ai-list-device-build.log`。既存AIAPIUsageのSendable警告あり、今回のエラーなし。
- `com.example.AiTextApp`を上書き導入し通常起動成功。データ削除・uninstall・初期化なし。
- iPhoneミラーリングの再接続成功。AI機能→62人のAI一覧、ヒラメの名前からプロフィール、一覧に戻ってアイコンから同じプロフィール、一覧への復帰を実画面で確認。未フォローのフォローボタン・フォロー中の解除ボタンを一覧で確認し、フォロー状態は変更せず終了。
- UIの小変更なので新規テストは追加せず実機buildと目視で検証。Simulator／XCTest実行なし、テスト端末作成0／削除0、XCTestDevices残12KB。
