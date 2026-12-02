# Web UIとiPhoneへの反映

- 本人の明示依頼による既存SecondBrain配布としてMATCH。未コミット・並行作業を保持。
- Web本番のAWS account／CloudFormation Outputs／S3 bucket／Distributionを照合。環境別config.jsは保持し、差分5ファイル（app.js／index.html／style.css／workspace-modes.js／workspace.js）を配布。
- 配布前退避：`/private/tmp/secondbrain-web-ui-before-20261121231153`。
- S3再取得一致、CDN invalidation `I1LSE9KX1U45EJE0MAD8ANIMWQ` Completed。CloudFrontから5ファイルの配布時SHA一致を確認。
- 配布時app.js SHA：`0c1075c094bb4583c876d45decd4fe74d306fb0d674874a5150177ef86df73b2`。配布後にローカルの別作業で見送り理由の文言1件が追加されたため、手元最新版とは一致しないが今回のUIは配布済み。後続差分を再配布していない。
- Vespera（iPhone17e／00008150-000C54280E33401C）接続を確認。既存DerivedData `/tmp/secondbrain-reply-derived` と既存署名で実機build成功、`com.example.AiTextApp`へ上書き導入・引数なし通常起動成功。ログ `/tmp/secondbrain-ui-device-release.log`。
- Web51件成功。ブラウザ認証後の操作・実機ジャンル検索の目視は未実施。
- API／Worker／認証設定の変更なし。データ削除・初期化・uninstallなし。Simulator／XCTest実行なし。テスト端末作成0／削除0、XCTestDevices残12KB。
- 配布後、ユーザーから画面ごとのURLとブラウザの戻る動作について相談あり。今回の配布には履歴対応を含めていない。
