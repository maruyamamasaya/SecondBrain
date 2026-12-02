# 管理Webの運用ダッシュボードとモーダル拡大

## 実装

SecondBrain管理WebとしてMATCH。Git root・CURRENT・既存ガイド・API・生成Workerとテストを照合し、他の未commit変更を保持。

- 人物編集dialogを680→最大1040px・画面内94dvhに拡大。小画面の左右余白・内側paddingを維持。
- 管理GET /v1/status?operations=1だけに運用サマリーを追加。全体OFF・JST2〜8時・キー未登録・担当なし・日次上限・現在予定枠の担当者休止を区別。leaseの有効期限内は処理中として扱う。設定と記録からの判定であり、Scheduler自体の生存監視ではない。
- 最終保存成功はPOSTSとARTICLES各最新レコードを比較。直近失敗はJOBSを最大5ページ×100件から実時刻順に選び、取得件数・最古時刻・打切り有無を表示。90日TTLと照合範囲を明記。過去失敗と現在の障害を混同しない。
- 更新ボタンでサマリーと当日件数を再取得。更新中は古い取得日時を示し、取得不能なら未確認／過去snapshotと明示。履歴画面への導線を追加。
- 読み取りのみ。生成・設定変更・有料費用照会・常時pollingを追加しない。本文・HTML・archive・秘密値はサマリーに返さない。

## 検証と配布

バックエンド84件、認証JS3件、node --check、git diff --check成功。追加3テストで停止・夜間・人物休止・lease、最終投稿/記事、ページを越えた失敗、500件上限、本文除外・非書込・opt-inを確認。初回はQuery呼出し数の期待が人物catalogの1回分不足していたため8回へ訂正し全件成功。

最新本番ZIPにhelperとstatus差分だけを適用。本番版＋差分9テスト成功。API専用Change SetはApiFunctionとIntegrationのみ、UPDATE_COMPLETE。CodeSha256一致・Worker CodeKey保持。API ZIP SHA-256: e579359bd6f7ea47d2c724a3f45ab143de8f8ec0ea425e97a038e28698495bb6。管理HTML/JS/CSSをS3配置・CloudFront更新。

本番Chromeで最終投稿成功11:33:57・直近失敗11/19 12:44:08と235件確認を表示。最終確認11:37:37には通常運用で最終成功が11:37:12「どうでも便」の記事へ更新され、担当者休止期限17:36:55・236件の履歴表示へ変化することを確認。今回生成操作は行わず、別作業と通常運用による保存を読み取った。状況更新・履歴への遷移も成功。

モーダル幅1040px（viewport1200px）、狭い画面の運用グリッド1列・横見切れなしを確認。viewport復帰済み。人物編集の保存・本番の停止操作は実行せず。
画面記録:
- /private/tmp/secondbrain-workspace-deploy/operations-dashboard.jpg
- /private/tmp/secondbrain-workspace-deploy/persona-wide-dialog.jpg

iOS build・Simulator未使用。テスト端末作成／削除0件。XCTestDevices容量は未計測。
