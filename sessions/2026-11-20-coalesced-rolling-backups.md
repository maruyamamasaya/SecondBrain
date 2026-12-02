# rolling backupの集約と復旧保証

- Project Context: MATCH。保存ごとのDB全体snapshotによる負荷を、正本のcommitを変えずに削減した。既存未コミット作業を維持。
- 通常のバックアップ対象保存はdirtyにして最初の更新から5秒後のutility queueへ集約。後続保存で期限を延ばさず、成功後の明示flushは予約を無効にする。起動時の基準snapshotと明示外部完全backupは即時作成を維持。
- 同期本文／画像の完了、アプリ背景移行（UIKit background task付き）、Repository解放時に未反映分をflush。変更カウントを照合し閲覧数だけの更新も境界で保全。変更なしでは世代を進めない。
- 新snapshot完成前に旧最新を消さず、旧最新の一時copy→旧世代rename、新snapshot→最新renameとする。失敗時はdirtyを保持して再試行。世代切替中断では最新と旧世代が同じ復旧点となる場合がある。
- 追加snapshotの復旧点は直近成功時点。正本の各保存は既にcommit済みだが、強制終了直前の更新と正本破損が重なった場合は追加snapshotから直近分を復旧保証しない。5秒はOS停止・lock待ち・容量不足中まで含めた上限保証ではない。判断はdecisions/0020-coalesced-rolling-backups.md。
- Core検証: RollingBackupTests／既存2世代テスト／ExternalBackupTestsの18件成功。その他のCore回帰223件成功（新規RollingBackupTestsを除外して無用な遅延試験の再実行を避けた）。後者には前者の既存テストも含むため件数を合算しない。
- 連続40投稿＋写真＋削除の前後で正本の即時commitとsnapshotの集約を照合。写真・削除状態の復旧、snapshot作成／世代copy失敗時の旧世代保持と再試行、解放時flush、追加保存による期限の非延長、閲覧数だけのflushを検証。
- 実機の背景移行・強制終了・容量不足・大きいDB・書込量・スクロールはQUALITY_BACKLOG.mdのPERF-QA-03へ追加。実機導入・起動・操作、AWS書込、デプロイは未実施。
- 指定Simulator UDID向けに既存/tmp/secondbrain-reply-derivedでビルド検証。テスト端末の作成／削除0件、XCTestDevices残容量12K。端末データ変更なし。
- 最終の自動再試行登録を含む指定Simulator向けビルド成功。`git diff --check`成功。
