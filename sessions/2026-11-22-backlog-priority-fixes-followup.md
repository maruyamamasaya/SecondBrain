# 残課題の優先修正・続き（2026-11-22・未検証）

## 対象

「テストは引き続き後回し、残課題を修正できるものから優先度順に」の依頼。SecondBrainの品質課題としてMATCH。Git root、AGENTS、CURRENT、前回の優先修正、CODEMAP、TERMINOLOGY、TESTING、OPERATIONSと関連実装・テストを確認。前回分・並行更新を保持し、P1の保存／復元・認証終了との競合・残る同期DB処理を修正した。

今回はテスト・build・構文検査・ブラウザ／Simulator／実機操作・本番照会・デプロイを行っていない。静的な差分確認のみ。既存のUI／backend失敗を成功へ変更しない。

## P1：外部バックアップと復元（PERF-QA-07／10、UI-18）

ExternalBackupManagerの外部完全バックアップ作成、選択ファイル検証、pending準備をTask.detachedへ移動。security-scoped resourceの開始／終了を背景操作内で対応させる。既存ExternalBackupServiceとSQLite repositoryの排他境界を使用し、保存結果・bookmark・最終日時の画面反映はMainActorで行う。書込を画面ライフサイクルの取消に結び付けず、開始した処理は完了を待つ。

isBusyを同期的に立てて二重開始・保存先変更を拒否。画面に操作別の進捗を表示し、処理中はフォーム・戻る・スワイプ終了を抑止。先行した保存先確認は世代を無効化し、古いbookmarkで上書きしない。復元確認と結果通知を処理中に重ねない。

RestoreCoordinator.stageRestoreへ任意のexpectedManifestを追加。確認画面で表示したmanifestと選択元の再検証結果、さらにコピー後のmanifestが一致する場合だけpendingを公開する。確認後／コピー中に別世代へ変われば拒否し、一時領域だけを掃除する。既存のpending・現DBの保全、起動時適用・rollbackは保持。既存呼出しは引数省略可能。

## P1：認証終了前の応答と待機通信（WEB-UI-09／10／11／13）

user-profiles.jsへresetとsession世代を追加。showLoginでdialog・名前／@ID入力・選択画像・一覧・編集中baselineを消し、進行中の処理を無効化する。取得／保存／新規作成／切替／画像取得の遅延応答は、新しいsessionへ反映・reloadしない。旧処理のfinallyは新sessionのbusy／disabledを変更しない。再ログイン後は、認証済み一覧に実在するIDだけをローカル保存済み選択として復元する。

共通apiにもsession世代を追加し、待機queue通過後・token取得後・HTTP応答後・JSON解析後で確認する。GET再試行は元の世代を引き継ぐ。ログアウト後の待機中PUTやGET再試行が、次のログインのtokenで送信されることを防ぐ。古い401は新sessionの認証を解除しない。操作通知の世代も無効化して旧結果を表示しない。

既にサーバーへ到達した書込の取消・rollbackは保証しない。応答を捨てることと未保存であることは別であり、再ログイン後に取得して確認する。

## P1：AIレター確認のDBアクセス（PERF-QA-11／07）

ThoughtStore.checkRelevantLetters内の本人発言取得、関心サマリー保存、候補投稿／生成出典取得、試行予約、生成後の本人発言再取得、レター確定保存を背景へ移動。表示の公開はMainActorへ戻ってから行う。生成前の取消と受信OFF、保存直前のフォロー／受信ONを確認する。

48時間の関心、候補150投稿、24時間3試行、重複source予約、score／原文根拠、フォロー条件は維持。予約後の取消では試行枠を返却しない。AI Usage記録など他の同期経路をすべて解消したとはしない。

## 後日の一括確認

| ID | 後日の確認条件・関連既存テスト |
| --- | --- |
| PERF-QA-07／10、UI-18 | 外部backup／検証／準備中の画面応答、連打・保存先変更・戻る／終了の抑止、結果通知。ロック・容量不足・scope失敗・bookmark更新失敗。失敗後の再選択／再試行。ThoughtTimelineTestsのbackup群、ThoughtDatabaseStartupTests、WorkspaceRestoreIntegrationTestsを使う。実機正本を初期化しない |
| PERF-QA-10 | expectedManifest一致は成功、確認後にbackup世代を更新・コピー中にmanifest変更はpending未公開、現DB／既存pending不変。引数省略の互換呼出しと実起動での適用 |
| WEB-UI-09／10／11／13 | test_admin_user_profiles.cjsでGET／保存前GET／PUT／新規POST／切替／画像取得／一覧再取得を止め、reset→新ログイン→旧応答解放。旧入力・画像・revision・通知・reloadが復活せず、新しい操作のbusyが解除されないこと |
| WEB-UI-09／13 | test_admin_api_retry.cjsとauthのfixtureで、queue待機PUT・429／network待機GET・token更新待機・JSON待機を認証終了後に再開し、次sessionのtokenで再送しないこと。旧401で新sessionをlogoutしない。通常のpaced queue／3回GET再試行は保持 |
| PERF-QA-11／07 | AIレターの既存Core／UI群と隔離データで、準備／予約／確定保存中のスクロール、受信OFF・取消・フォロー解除・DB失敗・生成後保存失敗を確認。件数・根拠・重複／試行枠・通知・既読の境界を維持すること。有料AIによる検証は行わない |

## 残件

本番artifact整合・Worker入力予算の配布範囲（OPS-01／API-01）、共有権限、反応同期、AI削除通知・ごみ箱、1000人対応、実機性能・破損／中断・VoiceOver等は継続。今回対象も未検証・未配布として課題表へ追加した。

テスト端末作成0／削除0。XCTestDevicesは未使用・容量未計測。既存Simulatorデータ・DerivedDataの削除なし。依存追加・schema変更・実データ変更・commit／pushなし。
