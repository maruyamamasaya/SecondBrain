# YouTube対応版をVesperaへ上書き導入

- 本人から実機への導入と接続再確認を明示依頼。SecondBrainの実機配布にMATCH。Git root、CURRENT、先行session、TESTING／OPERATIONS、対象コードと既存の配布先を確認。
- 通常sandbox内のdevicectlはCoreDeviceService初期化タイムアウトだったが、必要な端末アクセス権限で再確認すると、接続済みVespera（iPhone 17e）を認識。対象UDID `00008150-000C54280E33401C`を明示して以後の操作を行った。他の実機へは導入していない。
- 最新ソースを既存の署名・`/tmp/secondbrain-reply-derived`でDebug実機build。`-destination 'platform=iOS,id=00008150-000C54280E33401C'`、自動Package解決を無効化して既存依存を再利用。BUILD SUCCEEDED。ログは`/tmp/secondbrain-youtube-device-build.log`。
- `devicectl device install app`で`com.example.AiTextApp`を既存アプリへ上書き導入成功。アプリのuninstall・データコンテナ削除・データ初期化なし。
- テスト用引数・起動環境を付けず`device process launch`で通常起動成功。インストール・起動のJSON結果もsuccess。結果は`/tmp/secondbrain-youtube-device-install.json`、`/tmp/secondbrain-youtube-device-launch.json`。
- 今回の完了範囲は実機build・導入・通常起動。YouTube3担当の画面表示、選別条件と同期の目視確認、新しい定期投稿の保存は実施していない。AWS／Webの設定・投稿は変更していない。
- コード変更なし、配布状況の文書更新のみ。XCTest未実施、テスト端末作成0・削除0。XCTestDevicesのファイル総量10,244 bytes。DerivedData・既存Simulatorデータの削除なし。
