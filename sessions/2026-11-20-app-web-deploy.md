# iPhoneアプリとWebの配布確認

- 明示依頼に基づくSecondBrainの既存配布としてMATCH。既存未コミット変更を保持。
- Vespera（iPhone 17e、00008150-000C54280E33401C）の接続を確認し、既存DerivedData `/tmp/secondbrain-reply-derived` と既存署名でDebug実機build成功。ログ: `/private/tmp/secondbrain-app-web-deploy-build.log`。
- `com.example.AiTextApp`へ上書き導入・起動引数なしの通常起動成功。アンインストールやデータ初期化はなし。操作列の実画面確認は未実施。
- AWSのSTS accountとCloudFormation Outputsを照合。Webの環境別config.jsを除く全静的ファイルが本番CloudFront配信とローカルでバイト一致。直前配布済みのため追加アップロード・無効化は不要。認証設定、API、Workerは変更していない。
- 配信物退避: `/private/tmp/secondbrain-web-deploy-20261120185233`。認証後のブラウザ表示は今回未確認。
- Homebrew Nodeで管理JSテスト34件成功。git diff --check成功。Simulator／XCTestの実行なし。テスト端末の作成0件・削除0件、XCTestDevices残容量12KB。
