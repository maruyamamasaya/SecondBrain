# 管理Webの資料と人物の対応・登録者記録

SecondBrainの管理WebとしてMATCH。Git root・CURRENT・管理UI・資料PUTとnotes/machine経路を照合。既存の未commit変更を保持。

## 実装

- 資料ごとにPERSONAS.documentIdsから許可人数と人物名を表示。人物名を押すと既存の詳細編集へ移動。人物カードからの詳細表示も同じopenPersonaを共用。
- 人物側の資料選択へタイトル/パス検索、選択済みのみ表示、選択/表示/全件数を追加。DOMの表示だけを変えるため選択は失わない。利用不能になった既存選択の保持も従来どおり。
- 資料一覧検索は許可人物名も対象。許可設定と実際の参照履歴を区別。
- 資料作成時にcreatedAt/createdBy/createdVia、更新時にupdatedAt/updatedBy/updatedViaを保存。認証後のrawPathを基にowner(admin/notes_sync)とsync_service(machine_sync)を記録し、payloadの偽装作成者情報は採用しない。過去のcreated系を保持し、旧資料の未記録値を推測で埋めない。
- 作成者は原文の著者ではなくAWSへの登録者・操作元と説明。メール・認証ID・tokenを記録しない。

## 検証・本番

最終バックエンド全94件成功。新規2件で作成者偽装拒否・管理→notes更新・作成者保持・競合・旧資料未補完・machine操作元を確認。JS12件成功（資料検索/選択保持と操作元表示2件追加）、node --check・git diff --check成功。

別作業のフォロー変更が並行中で、初回全体テストはその箇所で失敗。最新状態で再実行し全94件成功。API配布物の資料関連10件も成功。最初の変更案は適用直前に本番の別更新を検出して実行せず、最新本番ZIPへ資料のhelperとitem.updateだけを載せ直した。

API限定Change SetはApiFunctionとIntegrationのみ。最新の本番parametersを照合後に適用しUPDATE_COMPLETE・CodeSha256一致・Worker CodeKey保持。API ZIP SHA-256: 5f599a3e43f49b6240e5e8d2c09a828d4ed2977abed459c776b80dbb1f2a9165。管理HTML/JS/CSSを配置・CloudFront更新。

本番Chromeで81資料、許可人数0人/該当なし、作成者/更新者未記録、資料名検索を確認。現在の本番人物には内部資料の参照許可設定がないため、許可人物名がある状態の本番確認は未実施。試験目的で参照許可を保存しない。

人物詳細で資料名検索→表示1件→未保存チェック→選択済みだけ表示→検索解除でも選択1件保持を確認。未保存チェックを解除し選択0件へ戻し、保存せず閉じた。UIのチェック後にフィルターで対象が隠れるため自動操作が再照合に失敗したが、AXと件数で選択0への復帰を確認。資料の登録・更新・削除、本番許可設定の保存は実行せず。新しい操作元記録はモックAPIテストで検証済み、実資料更新での表示は次の通常更新から。

画面記録:
- /private/tmp/secondbrain-workspace-deploy/document-permissions.jpg
- /private/tmp/secondbrain-workspace-deploy/persona-document-search.jpg

iOS build・Simulator未使用。テスト端末作成／削除0件。XCTestDevices容量は未計測。
