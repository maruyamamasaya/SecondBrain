# フォロー対応の本番AWS・Vespera配布

対象はSecondBrainの既存AWSとVespera（iPhone 17e）。既存アプリ・投稿・DBを削除せず上書き導入。接続先アカウント・スタック・最新API/Worker ZIPを照合。最新API配布物を基にservice.pyのフォロー対応だけを反映し、他ファイルは保持した。

## 配布

- API/Worker ZIP SHA-256: `a863563a3bed116d42c18492ff54610256e7dc5cc4908f05ee78adeeea79df17`。両LambdaのCodeSha256一致、UPDATE_COMPLETE。
- 既存テンプレート・設定値を保持してCodeKey/ApiCodeKeyのみ更新。ScheduleRoleやSchedulerのChange Set項目はWorker ARNへの派生参照のみで、権限や周期は変更しない。
- 実機で初回403を発見。API処理だけでなくGatewayの専用ルートが必要だったため、JWT＋secondbrain/appのGET/PUT `/v1/app/personas/{id}/follow`を追加。既存テンプレートを基にルート2件のみのChange Setを確認し適用、UPDATE_COMPLETE。IaCと認証ルートの回帰テストも更新した。
- 管理JSは本番S3とローカルの差分なし。フォロー人数・0人の自動生成休止表示を管理画面で確認。
- Vespera `00008150-000C54280E33401C`向けbuild成功、`com.example.AiTextApp`を既存データ保持で上書き導入・通常起動。

## 検証

- 本番配布ZIPを展開したsrcでPython94件成功。管理JS12件成功。Gateway追加後のバックエンド／IaC68件成功。
- 12:14:07 JSTの定期Workerがフォロー0人を評価し、`SYSTEM/FOLLOW_ACTIVITY`にno_followed_persona・候補0件を記録。生成前の判定で、生成試行101・投稿84のまま。
- 12:15:25 JSTに実機でナビィをフォロー。DynamoDBのfollowing=trueと更新日時一致。アプリ通常再起動後も「フォローを外す」「フォロー中」を表示し、サーバーからの復元を確認。
- 12:19:05 JSTの自然な5分周期Workerで候補がナビィ1人のみとなり、12:19:13にjob `2026-11-20-147`がpostedで完了。日次attempts101→102、posted84→85。人物や生成枠を変更せず、フォローだけで再開した。
- 実機で解除し、following=falseをサーバーで照合。管理Webも「フォロー0人・自動生成休止」に戻る。解除後の件数はattempts102・posted85。
- 既存Worker／既存ScheduleRoleを使う単発確認 `secondbrain-personal-follow-check-8efffa97` を12:21:14 JSTに予約。再試行0、ActionAfterCompletion=DELETE。新しい権限・定期実行の追加なし。12:21:59 JSTに同Workerがno_followed_persona・候補0件を記録し、attempts102／posted85で増加なし。完了後ResourceNotFoundExceptionで自動削除済みを確認。
- 実機画面記録: `/private/tmp/secondbrain-follow-deploy/iphone-following.png`、`iphone-unfollowed.png`。

`SYSTEM/FOLLOW_ACTIVITY`は通常Workerがフォロー条件を評価した日時・実行種別・対象UUID・対象有無だけを記録する。本文・認証情報は含めない。検証のためにIAM権限拡張やAPI所有者claimsの偽装、生成上限緩和は行わない。

Simulator/XCTestは実行せず、テスト端末作成0・削除0。XCTestDevices残容量12KB。

## 完了状態

本番AWS・Vespera配布と、実機操作→サーバー永続化→自然な定期生成→解除→実Workerの非生成を確認完了。最終状態は検証対象ナビィのフォロー解除、全候補0人。通常の自動投稿enabled・1日200試行・既存5分周期は保持する。フォローされた人物が再び通常条件で対象になる。既に開始した生成料金は取り消せない。解除後の単発確認では生成試行・保存数とも増えなかった。

確認データは `/private/tmp/secondbrain-follow-deploy/verified.json`、フォロー中の自然投稿結果は`job-follow-on.json`。配布物94テスト、認証ルート追加後68テスト、管理JS12テスト成功。初回のstaging検証は補助scripts未コピーによる2 import errorを修正して全件成功。既存データ・実機アプリ・DerivedDataの削除なし。
