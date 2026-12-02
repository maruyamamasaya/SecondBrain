# 次週プランの背景保存・複合復元回帰

## 対象

ユーザーの継続依頼に従い、SecondBrainの残課題のうち実機不要の作業を進めた。P1 PERF-06の次週プラン確定とP2 QA-01の複合回帰。既存の多数の作業差分を保持し、AWSへの配布・実機操作は行っていない。

## 実装

- ThoughtStore.saveWeeklyPlanをasync／Bool返却へ変更し、SQLite保存をTask.detachedで実行する。保存中の再実行を拒否し、成功時だけ下書きを確定する。失敗時には編集内容と下書きを残す。
- WeeklyPlanEditorは送信時の編集内容を捕捉。保存中はフィールド・確定・キャンセル・スワイプ終了を無効化し、成功時だけ閉じる。
- commit後は旧週間読込IDを無効化する。同じ対象週の編集では作成日を維持し、別週のプランの作成日を引き継がない。
- WorkspaceRestoreIntegrationTestsを追加。隔離SQLiteに本人の写真2枚・タグ・ブックマーク、モックAIの投稿・生成写真、本人返信・AI返信、削除済みニュース台帳を保存し、外部backup→stage→起動時復元で照合する。バックアップ後の変更と復元先の旧データの除外、二重適用の無害性、復元後の同じAI返信／ニュースの重複拒否、AIモック呼出しが計2回のままであることも確認する。

## 検証

初回の複合testは、作成直後のメモリ上の値とSQLite取得値の時刻精度差で返信previewがinvalidRequestとなった。通常の準備経路と同じく保存済みの投稿・人物を取得してpreviewへ渡すfixtureに修正し、成功。削除時刻の厳密比較にも固定日時を使った。

- 関連Core23テスト／5 suites成功。WorkspaceRestoreIntegrationTests、WeeklyReviewTests、ExternalBackupTests、NewsPublicationLimitTests、ThoughtMediaTests。ログ `/private/tmp/secondbrain-composite-regression.log`。
- 指定Simulator iPhone 17e／iOS 26.5／EB3A49ED-6553-4D7E-B933-387951643EAB向けbuild成功。ログ `/private/tmp/secondbrain-weekly-plan-build.log`。
- git diff --check成功。
- XCTestDevicesは開始・終了とも12KB、UUIDフォルダの新規作成0／削除0。Simulatorデータの初期化なし。今回はXcodeのUI testは実行せずbuildだけとした。

## 残る確認

次週プランの保存・連打・閉じる抑止・失敗時の編集保持・再試行はQUALITY_BACKLOGのPERF-QA-09へ追加。QA-01の実iCloud／実API／実写真の表示／復元画面を合わせた確認は未完了として保持する。今回の写真fixtureはDB形式の検証用で、画像デコードの検証ではない。実機性能の改善率は未計測。
