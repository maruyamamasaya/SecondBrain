# ワークスペース管理の人物カード

SecondBrainのCloudBackend管理Webに該当するためMATCH。既存の未コミット変更を保持。

- デスクトップ（1050px超）は5列、1050px以下は3列、600px以下は2列、360px以下は1列。
- 丸い既存JPEGアイコン、名前＠役割、1行の紹介（関心語を優先、未設定なら人物像）、自動投稿状態を表示。アイコンがない場合は名前の先頭文字。
- カードをクリック／タップ／キーボードで開くnative dialogへ詳細・編集欄を移動。閉じる・Escape、保存、削除確認、資料選択を保持。
- 管理GET /v1/personasにarchive由来のrole・iconDataだけを追加。archive自体とapp向けAPIの応答は従来どおり。
- バックエンド全76テスト、認証JS3テスト、node --check、Python構文確認が成功。初回検証でローカル変数による既存persona関数の遮蔽を検出し、変数名を修正して全件再検証した。
- 本番AWSへの反映、実ブラウザの表示・操作確認は未実施。

iOS build／Simulator未使用。テスト端末の作成・削除0件。XCTestDevices容量は未計測。

## 本番反映と文章量調整

本人の本番反映依頼に基づきAWS接続先を照合。未反映のブログ機能を混ぜないため、本番API ZIPのservice.pyへ管理一覧の表示metadata差分だけを適用。API専用Change Set（ApiFunctionとIntegrationのみ）でUPDATE_COMPLETE。CodeSha256と配布ZIP一致、Worker CodeKey保持を確認。配布物SHA-256はc7bb22023f471c14b22162cd6bf16108548f11824837cee89e059de300bf805a。本番版＋差分のAPIテスト3件成功。

index.html/style.css/app.jsのみS3配置・CloudFront invalidation。追加要望で名前・役割・紹介を各1行へ制限し、重複する名前と役割の後続説明を一覧から省略。状態は「稼働中／休止中」、引き継ぎ説明はdetailsへ折りたたみ。元の人物設定は変更しない。

本番の通常ログイン済みChromeで35人、既存アイコン、デスクトップ5列、簡潔表示、カードから詳細dialog表示・閉じるを確認。保存／削除は実行せず。スクリーンショット: /private/tmp/secondbrain-workspace-deploy/persona-grid.jpg。最終UI変更はnode --checkとgit diff --check成功。スマホ実表示は未確認。

## 短い肩書き（追加調整）

一覧の役割を「読書案内人」「技術ドクター」「日常の相棒」「映像編集者」など短い表示専用肩書きに置換。既存人物は名前別の表示辞書、公式アカウントは「公式窓口」、未知の人物は8文字以内の既存roleまたはアカウント種別の肩書きを使う。人物設定・生成promptは保持。役割行のellipsisを解除し、狭い幅では全文を折り返す。

node --check・git diff --check成功。接続先アカウント照合後、app.js/style.cssを本番配置・CloudFront invalidation実施。本番Chromeで35人の肩書き表示、横方向の見切れ0件を確認。画面記録: /private/tmp/secondbrain-workspace-deploy/persona-titles.jpg。iOS・Simulator未使用（端末作成／削除0件）。

## 短い紹介と2〜7列

本人の追加要望で表示用紹介文を短い一文へ書き直し、.75rem・行高1.6・2行分の最小高さへ変更。ellipsisや行数による切り捨てを使わない。人物設定は維持。短縮後も関心語・元の役割で検索可能。未知の人物には短い共通紹介を表示。

ウィンドウ幅に応じて2〜7列（680/900/1120/1360/1580pxで3/4/5/6/7列）、main最大1728px。app.js/style.cssを本番反映・CloudFront更新済み。node --check・git diff --check成功。本番35人をブラウザで検証し、実測幅487/1125/1500/2125pxで2/5/6/7列、全紹介文が2行以内・横方向の見切れ0件。viewportは検証後に元へ復帰。画面記録: /private/tmp/secondbrain-workspace-deploy/persona-introductions.jpg。Simulator未使用、端末作成／削除0件。

## 名前の全文表示

本人の追加要望により名前のellipsisとnowrapを解除。.95remから.85remへ微縮小、行高1.5・2行分の最小高さで折り返し表示。行数で切り捨てず、既存35人は2行以内に収まる。本番style.cssのみ配置・CloudFront更新。git diff --check成功。Chrome実測幅350/487/1125/1500/2125pxで全35人の名前を確認し、2行超過・横見切れ0件。viewportは復帰済み。画面記録: /private/tmp/secondbrain-workspace-deploy/persona-names.jpg。Simulator未使用、テスト端末作成・削除0件。

## 自動投稿状態を小さな丸へ

「稼働中／休止中」の独立行を撤去し、名前の左へ6pxの丸を配置。人物のenabledに応じてONは緑の塗り丸、OFFは濃いグレーの中抜き丸。title・aria-labelで「自動投稿ON／OFF」を保持し、色以外にも形と読み上げで識別可能。状態は人物の担当設定を表し、実行中の処理や全体設定の稼働保証ではない。

node --check・git diff --check成功。接続先照合後app.js/style.cssを本番配置・CloudFront更新。35人の6pxアイコンとONラベル、幅350/2125pxで名前の2行以内・横見切れ0件を確認。現在の本番人物は全員ONなのでOFFの実データ表示は未確認。設定変更は行わず。画面記録: /private/tmp/secondbrain-workspace-deploy/persona-status.jpg。Simulator未使用・端末作成／削除0件。

## 余白縮小とカード寸法の統一

本人の依頼によりカード内paddingを上下24→16px・左右12→10px、項目間8→6pxへ縮小。600px以下では上下12px・左右8px。カード間16→12px（小画面10px）。名前・紹介の2行分枠を保持し、grid-auto-rows:1frで全行の高さを揃えた。列幅も均等。紹介文は無理に長くせず既存の短文を維持。

git diff --check成功。AWS接続先照合後style.cssのみ本番反映・CloudFront更新。ブラウザ実測幅350/1125/2125px、全35枚の高さがそれぞれ208.1/232.1/232.1pxで一致。幅は均等（小数丸め最大0.02px差）、カード内の縦横overflow0、名前・紹介の2行超過0。viewport復帰済み。画面記録: /private/tmp/secondbrain-workspace-deploy/persona-compact.jpg。静的CSS変更のためiOS build・Simulatorテスト不要。テスト端末作成／削除0件。
