# ISS-022 投稿停止の既存診断入口（2026-11-26）

## 結果

通知の追加実装は行わず、既存の管理診断を調査した。本番の現在値は未取得で原因未確定。リポジトリ内には本番の最新状態をローカルだけで確定できる読み取り診断は見当たらない。`check_deploy_permissions.py` はAPI作成/削除を伴うため診断に使用していない。既存ローカルの診断テストだけを実行した。

## 正式な入口と本人の具体的手順

以前本人が使った管理URL `https://d21p2t01zzan3k.cloudfront.net/index.html` を、既存の本人ログインで開き、「設定・運用 → 稼働状況・設定 → 状況を更新」を押す。今回URLのネットワーク検証・ブラウザ操作・認証はしていない。

確認する非秘密情報は、取得日時、停止/休止理由、キー登録済み/未登録（値ではない）、本日の試行数/上限、予算停止の有無、最終保存の日時、直近エラーの日時/分類。この更新ボタンは `refreshOperations` → `GET /v1/status?operations=1` → `operation_summary` の正式経路。GETはSecrets Managerのdescribe_secretで登録メタデータのみを調べ、キー値を取得しない。設定変更・生成は呼ばない。既存の管理認証/admin scopeを要するため、こちらで勝手な認証やトークン取得はしていない。

必要に応じ、同じ画面の「実行の統計を見る」で直近の成功/失敗/見送り・中止を確認する。見送りには資料不変、根拠不足、重複等の表示がある。JSON全体、ペルソナ本文、投稿全文、キーや画面上の認証情報は共有不要。上記の日時と固定状態だけでよい。

## 解釈の境界

理由なしの「次の実行枠を待っています」は設定上の妨げがないだけで、Schedulerの実発火成功を保証しない。キー登録済みはOpenAI接続成功の証拠ではない。直近エラーは過去の履歴であり現在も失敗中とは限らない。最終保存は投稿/記事を含む全体値で、人物別件数ではない。JOBSは最大500件・保持90日の範囲で、workerの早期終了全件を含む保証はない。単なる0件・無変更・休止を障害にしない。

## ローカル検証

既存 `test_backend.BackendTests` の `test_operations_summary_stops_and_rest_lease_are_readonly`、`test_operations_history_finds_errors_after_first_page_and_excludes_payloads`、`test_operations_quiet_hours_history_cap_and_opt_in` の3件成功。Motoの合成データだけを使用。AWS_CONFIG_FILEとAWS_SHARED_CREDENTIALS_FILEは/dev/null、metadata無効、ダミー資格情報を明示。socket.connectを例外化して実ネットワークを遮断。既存テストの模擬table/secret作成はメモリ内のみで、実AWS書込みはない。実キー/ローカル認証設定/ログ本文/原本/実投稿/iPhoneを読まず、出力はテスト名と成否のみ。

アプリや通知コードの変更、認証、生成API、Chat送信、本番スケジュール、実クラウドアクセスはなし。作業記録のみ追加。iOSテストなし、テスト端末作成/削除0。XCTestDevices容量は対象外のため取得していない。
