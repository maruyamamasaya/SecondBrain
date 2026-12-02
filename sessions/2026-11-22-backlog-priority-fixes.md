# 課題表の優先修正（2026-11-22・テスト延期）

## 対象と境界

依頼「テストは後回し、修正できる課題を優先度順に対応」により、88件の確認表から具体的な不具合を修正。SecondBrainの品質課題でMATCH。Git root、AGENTS、CURRENT、TERMINOLOGY、CODEMAP、TESTING、OPERATIONS、関連コード・既存テストの場所を確認。既存の多数の変更と並行更新を保持。テスト・build・構文検査・ブラウザ／Simulator／実機操作・本番照会・配布は未実施。依存追加・schema変更・実データ変更・commit／pushなし。

## P1から実施した修正

1. **API-01：入力拒否と予算台帳。** `service.request_openai`で入力上限を予算予約より前に検査する。従来はTracker.callが先に予約し、その後transportの入力検査で拒否されると、外部呼出しがない入力をunknownCallsとして精算し、制限ON時の以後の生成を止め得た。transport側の検査も残し、直接呼出しでも秘密値取得前に拒否する。本番Workerへの既存入力予算の配布状況は解決扱いにしない。
2. **PERF-QA-10：復元準備時の候補保全。** `RestoreCoordinator.stageRestore`で、検証済みcandidateとmarkerを一時フォルダ内にそろえてからpendingへmoveする。従来は既存pendingを削除してから候補移動・marker作成を行っていた。既存pendingがある場合は削除／上書きを拒否して案内する。新しい準備が失敗しても既存候補と現DBを変更しない。適用・rollbackの既存処理は保持。準備済み候補を別世代へ置換できなくなることをOPERATIONSへ明記した。プロセス終了で残った今回の一時フォルダは自動削除しない。
3. **WEB-UI-09／07：プロフィールの保存済み状態。** AWS PUT成功後の投稿一覧更新失敗を保存失敗として返さず、再保存せず一覧更新する案内へ分離。localStorage拒否時も、AWS保存後のrevision・画面・未保存baselineは確定済み状態へ更新する。一方、プロフィール切替は選択先をブラウザへ保存できなければreloadせず停止し、元の活動主体を維持する。新規作成後の選択失敗では作成済みプロフィールを一覧から選ぶ案内を出す。

## 続けて実施したP2修正

4. **PERSONA-HEADER-QA-01：設定と監査の原子性。** `persona_headers.assign`の監査レコードをヘッダー更新と同じtransactionに含める。従来の「設定確定後にauditだけ失敗→API失敗」の経路を除去。既存設定は保持、全員設定済みなら書込なし、99人＋監査1件の既存上限を保持（現行人物上限96）。管理者／scope判定はserviceの既存経路を保持。
5. **ADMIN-09／WEB-UI-07：削除と休止の案内。** AI編集画面で、停止だけなら担当OFFで保存することを明示。削除確認には投稿・記事・画像・履歴・フォロー保持、iPhoneから自動削除しないこと、同じIDの再登録時に残存情報を再利用することを表示。削除キャンセルを成功扱いにせず、削除成功後の一覧取得失敗を未削除扱いにしない。削除・同期のschemaや連鎖削除は変更しない。ごみ箱・端末への削除通知・共有権限は未実装のまま。
6. **MEMORY-01：説明と選択ロジックの一致。** 記憶画面の説明を文字列一致優先・同点は更新順・最大12件へ修正。共有先・承認・時点を絞る既存ロジックは変更しない。意味検索ではない。
7. **DOC-01：現行入口。** CODEMAPの5タブ・検索・振り返り・AI設定導線とschema v32、OPERATIONSの現在の人数上限と通常の設定／記憶導線・復元準備手順を訂正。追加当時の人数や過去sessionsは保持する。

## 後日の検証キュー

今回は検証を実行していない。以下を課題表にも保持する。

| 対象 | 既存の関連テスト・後日追加する条件 |
| --- | --- |
| API-01 | `CloudBackend/tests/test_ai_input_budget.py`と`test_monthly_budget.py`。Trackerありの超過入力でreserve/settle/Secret/HTTPすべて未実行、台帳不変。正常境界で原文不変・通常の予算予約を確認 |
| PERF-QA-10 | `ThoughtCoreTests/ThoughtTimelineTests.swift`のbackup／restore、`ThoughtDatabaseStartupTests.swift`、`WorkspaceRestoreIntegrationTests.swift`。既存pending再選択で全ファイル不変、候補copy／検証／marker書込／move失敗、並行準備、起動時適用・再試行を隔離データで確認。実機正本は削除・破損させない |
| WEB-UI-09／07 | `test_admin_user_profiles.cjs`。GET/PUT失敗は入力保持、PUT成功後refresh失敗は保存済み＋新revision、localStorage拒否でも保存済みbaseline、切替／新規後の選択失敗はreloadなし・元ID保持。解除後に既存作成プロフィールを再選択できること |
| PERSONA-HEADER-QA-01 | `test_persona_headers.py`。更新または監査の条件／書込失敗で両方rollback、既存ヘッダー保持、上限・再実行・権限境界 |
| ADMIN-09 | `test_admin_ui_safety.cjs`等。取消でDELETEなし、成功でdialog終了、成功後load失敗でも削除済み表示、通常の停止操作はenabledだけ変更し他設定保持 |
| MEMORY-01／DOC-01 | 記憶の実表示と既存関連取得の対応、5タブの入口確認。VoiceOver・大きい文字・実機操作は既存キューで継続 |

既存のUI10失敗・backend3失敗は今回解消と判定していない。OPS-01の本番差分・API-01のWorker配布照合、複数利用者／共有権限、反応の端末間同期、規模拡大、性能実測・復元中断・実iCloud・VoiceOverは残る。未検証で配布せず、次回の一括検証後に配布単位を判断する。

テスト端末作成0／削除0。XCTestDevicesは未使用・容量未計測。既存Simulatorデータ・DerivedData削除なし。
