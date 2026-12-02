# AWS同期時のメインスレッド負荷改善

- Project Context: MATCH。既存の未コミット作業を維持し、ThoughtStoreのAWS同期・画像取得だけを修正。
- 人物取得時のローカルDB読込・archive JSON decode・人物import、投稿import、閲覧数のmerge／取得、画像の既存有無確認・Base64 decode／SHA256照合・保存をdetached taskへ移動。
- 同期専用の人物importでは人物ごとに全人物／タイムライン付随情報を再取得する処理を省略。DB保存成功後の端末の資料設定・自動投稿設定反映と、OpenAIへの設定統一は維持。
- 閲覧数は取得batchごとに辞書を一度だけ反映。背景処理待ちに進んだローカルの件数を古い結果で減らさない。
- 同期後の人物・一覧・付随情報・閲覧中の会話履歴も背景で取得。表示中の投稿配列、読込要求ID、会話IDが変わったら最大3回読み直す。競合が続けば保存済みデータとカーソルを保って同期エラーとする。表示中の件数を維持し検索も再実行。
- 投稿ページ内の保存を順にawaitし、完了後だけカーソルを保存する。UUIDによる冪等性と途中失敗時の再取得を維持。画像は本文とは独立して再試行。画像取得中に同じIDのキューが更新された場合は新しいキューを削除しない。
- SQLiteロック・保存ごとの2世代snapshot・ネットワーク人物別GETは維持。DBロックの競合や発熱が解消したとは未計測なので断定しない。全体snapshot頻度はPERF-QA-03、今回の実機確認はQUALITY_BACKLOG.mdのPERF-QA-06。
- 検証: `CloudPostTests|ThoughtViewTests|PersonaTests`をfilterにしたCoreテスト49件成功。保存・再取得の冪等性、削除済み保持、不正データ拒否、人物設定のtransaction、閲覧数mergeを既存テストで確認。アプリ側スケジューリングの実機回帰とは区別する。
- 指定Simulator UDIDに対するxcodebuild buildで検証。既存/tmp/secondbrain-reply-derivedを再利用。実機導入・起動、AWSへの書き込み、デプロイは行っていない。
- テスト端末の作成／削除0件。XCTestDevices残容量12K。既存端末データは変更していない。
- 最終のキュー競合保護を含むSimulator向けビルド成功、`git diff --check`成功。
