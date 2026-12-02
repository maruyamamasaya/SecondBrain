# AWS・外部API費用のソース監査

SecondBrainに関連する要求としてMATCH。Git root、CURRENT、TERMINOLOGY、TESTING、OPERATIONSと関連コードを確認。既存の多数の未コミット変更は保持。実装・本番設定・デプロイ・有料API実呼出しは変更／実行していない。

## 結論

無制限の再試行を避ける仕組みはあるが、請求総額の上限保証はない。本番の設定値・請求・配布コードとの一致は未確認。

- `CloudBackend/src/monthly_budget.py`: 月額制限は初期OFF（表示上の初期値10 USDは有効な上限ではない）。ON時は共通lease・外部呼出直前の条件付き予約・usage精算・不明料金時の停止を実装。ただし呼出前に最大費用を差し引かず、実行中の1回で上限超過し得る。AWS基盤とiPhone直接生成は対象外。
- `service.py`／`workspace.py`: 自動投稿の設定日次試行枠と手動会話の日次200試行枠は別。共通leaseで重複生成を抑止。人数上限だけでは月額上限にならない。
- `media.py`: 通常画像は全体ローリング24時間25枚、ブログ画像は別の日次3試行枠。通常25枚だけを総画像上限と解釈できない。
- `generation_preflight.py`: 同じ資料・設定によるニュース生成や見送りの短時間反復を抑止。創作の成功後は待機しない。
- `infra/template.py`: API Gateway 5 requests/s・burst20、Lambda／Schedulerの再試行0、ログ保持14日。定期起動は通常5分、公開情報15分、ニュース6時間、ブログ9〜23時毎時、週次日曜20時。通常設定がOFFでも公開情報取得系は先に実行され、AWS読書き等は継続する。DynamoDB PAY_PER_REQUEST。ReservedConcurrentExecutionsおよびAWS請求総額を止める制御はこのtemplateに見当たらない。スロットルは月額上限ではなく、継続アクセス・配信・保存容量の費用は残る。
- `OpenAIReviewSummaryClient.swift`／`AIAPIUsage.swift`: 入出力量の制限はあるがサーバー月額台帳を経由しない。端末生成を含む全体予算にはならない。
- `costs.py`: Cost Explorer取得は明示更新、成功24時間・失敗1時間待機、条件付き更新で同時照会を抑止。

## 検証

システムpythonではmoto／boto3不足。既存の`/private/tmp/secondbrain-cloud-venv/bin/python`を再利用し、月額予算10件・AI入力予算3件成功。preflightはpython3で2件成功。すべてローカルテストで本番AWS／OpenAIへ生成要求なし。Simulator未使用、テスト端末作成／削除0。

## 実行前の残確認

本番の月額制限ON／金額、現在消費、不明費用、外部プロバイダー側の制限とAWS費用通知を確認する。ユーザーの「全タスク完了後に実行」は対象が明示されていないため、本監査から勝手に生成・全テスト・配布へ広げない。CURRENTには未検証・未配布作業が残る。
