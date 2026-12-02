# 管理Webの肩書き・紹介編集

## 実装

SecondBrainの管理Web機能としてMATCH。既存の作業ツリーを保持し、CURRENT・TESTING・OPERATIONSと関連API/UIを照合。

- PERSONASのUUIDへdisplayTitle/introductionを保存。人物PUTのrevision制御を共用。省略時は既存値を保持するため未対応iPhoneの更新でも消えない。
- 10/18文字、必須、型・制御文字の検証。人物像・口調とarchiveの生成用roleは変更しない。iPhoneの表示への接続は今回対象外。
- Webの詳細に編集欄追加。旧データは既存の短い表示文を初期値として使い、保存時にUUIDへ固定。新規作成にも必須入力。保存済み値を優先し、改名で初期値に戻らない。検索は編集済み表示文も対象。

## 検証・本番

バックエンド全79件成功。保存・改名・旧app PUT・競合・不正入力・archive／画像設定保持の3テストを追加。本番ZIPへ差分のみを適用したAPIテスト6件成功。既存表示初期値が文字数上限内であることをNodeで確認。node --check・git diff --check成功。

API専用Change SetでApiFunctionとIntegrationのみ更新しUPDATE_COMPLETE。本番CodeSha256一致・Worker CodeKey保持を確認。API配布物SHA-256: 1a78c5240af4d27bd92220ee08f813dfe8e3b841b18f278d1ece334fe843af73。未反映ブログなど他の変更を含めない。index.html/app.jsをS3配置しCloudFront更新。

本番Chromeで「みなと放送部のミナ」の肩書きを「番組リサーチ」、紹介を「番組の下調べと質問づくりを担当。」へ保存。再読み込み後の一覧・再編集で保持を確認。人物名・人物像・検索設定は変更せず。35人の一覧を実測350/2125pxで確認し、名前・紹介2行超過／横見切れ0。viewport復帰済み。スクリーンショット: /private/tmp/secondbrain-workspace-deploy/persona-edit-saved.jpg。

iOS build・Simulator未使用。テスト端末作成・削除0件、XCTestDevices容量は未計測。
