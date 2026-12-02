# 管理Webのペルソナ設定JSON

- 要求は既存AWS管理機能に一致。設定JSONの書き出し、読込、人物別・項目別の変更前後、確認チェック後の復元を実装。本番反映済み。
- 管理専用format/version1、最大50人・3MB。UUID・参照資料・詳細設定・認証情報キーを検証。投稿・フォロー・資料本文・秘密情報は対象外、ファイルにない人物は保持。
- digest/revisionの再検証と条件付きDynamoDB transactionで設定・人数counter・監査ログを一括確定。競合で全件rollback。
- 本番稼働ZIPを基準にAPI差分のみ配布し、並行変更のWorkerを保持。CloudFormation UPDATE_COMPLETE、Lambda hash照合。静的3ファイル配布・CloudFront invalidation実施。追加で管理origin限定CORSにPOSTを許可し、実preflight 204と許可origin/methodsを確認。
- 検証: バックエンド110件、管理JS15件、node構文、cfn-lint、git diff --check成功。
- 本番Chromeで45人・1,276,660バイトのJSONを書き出し。1人分を貼り付け、変更なし→紹介文1項目差分→確認後適用→カード反映→元JSONから復元→再読込で元の紹介文を確認。全45人維持、フォロー表示維持。最後に元の1人JSONが変更なしになることを確認。
- ファイル選択の自動操作はChrome拡張のファイルURL権限不足で未確認。許可は変更せず、同じ解析処理を利用するJSON貼り付け経由で実証。全45人一括の最終previewはブラウザ接続終了により未確認（適用操作なし）。
- 証跡: /private/tmp/secondbrain-workspace-deploy/persona-restore-preview.jpg（元に戻す前の差分確認）。
- iOS変更・Simulator利用なし。作成/削除テスト端末は0台。既存の未コミット変更を保持し、commit/pushなし。
