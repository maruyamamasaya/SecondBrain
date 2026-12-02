# 毎日1記事とブログ専用画像枠

## 要求・判断

本人の依頼はSecondBrainの既存AIブログ拡張としてMATCH。Git root、CURRENT、AGENTS、関連コード・運用・テストを確認。類似投稿待ちと共有画像枠を解消し、画像付き記事を毎日自動作成する。

## 実装

- 毎日9時（Asia/Tokyo）を初回とし、未完了時だけ9〜23時の毎時枠で最大3試行。完了後は同日中に再生成しない。
- BLOG_DAILY/JST日付に試行・公開済み・記事ID・作成日時を保存。本文・画像metadata・日次公開済みと人物休止を同一transactionで確定。
- ブログ画像はBLOG_IMAGE_BUDGET/JST日付で最大3試行（失敗含む）。通常投稿のSYSTEM/IMAGE_BUDGET・24時間4枚と分離。従来の追加1枚検証枠は予約処理から撤去し、過去記録は保持。
- 日付で人物を巡回し、履歴3件以上の有効人物を選ぶ。人物別の通常投稿休止を待たず日次記事を作る。全体OFF・モデル許可・共通Worker lease・revision・同枠非再生成を維持。通常投稿200試行は消費しない。
- 類似投稿起点の記事も日次公開1件・最大3試行を共用。同日分完了・上限時はその人物の記事待ちを解除し、通常投稿を将来枠で再開可能にする。
- サムネイル／ヘッダーは既存iOSで1画像を共用するため、iOSコード・端末データの変更なし。

## 別作業との境界

同じ作業ツリーでフォロー制御が並行実装されていた。最初の作業ツリー全テストはフォロー仕様変更中の既存テスト2件が失敗。別作業の未反映機能を混ぜないため、本番API配布物d1b3b818…を基準に、今回のservice.py・media.py変更だけを隔離して検証・配布した。共有ソース上のフォロー変更は削除・上書きしていない。本番テンプレートにBlogScheduleだけを追加。

## 検証・配布

- 実際の配布コードと既存本番仕様に対応するテスト90件成功。隔離テストでは未配布のフォロー2テストとそのfixture変更を除外。cfn-lint・git diff --check成功。
- AWS変更セットのAddはBlogScheduleのみ、他はLambda参照先等のModify/Replacement=False。データ資源の置換なし。
- 本番UPDATE_COMPLETE。日次Schedule有効、cron(0 9-23 * * ? *)、Asia/Tokyo、Scheduler再試行0。Worker LastUpdateStatus=Successful。
- 最終ZIP SHA-256: 91fd9b4f60804921d7d463bca886d4adc046d44c18ba48ed9657425d26590175。Workerのbase64 SHA: kf2bT2CASSHX1GO8qIbUrcBG1EwYukjtlldCXSZZAXU=。
- 初日の実通信確認用に、既存実行role・kind=daily-blogの単発Schedule（再試行0・完了後自動削除）を登録。予算や記事待ちを手動投入せず、日次経路自体で本日分を作る。

## 実通信の確認

単発Schedule secondbrain-personal-daily-blog-check-2939e879 を12:08:28 JSTに予約。生成完了・画像専用枠消費・通常画像枠の非消費を確認中。


- 単発実行は12:08:41〜12:09:02 JSTにarticleで完了。パッチ博士の過去6投稿から「「直った」を急がないための、状態を残すトラブル切り分け術」を作成。記事ID a1190346-9c94-52d6-b7a9-b98ac4627b51、HTML 2,697文字。
- BLOG_DAILY/2026-11-20 はattempts=1・published=true・記事IDと保存日時を記録。ARTICLES実データのday・タイトル・人物・材料をGetItemで照合。
- BLOG_IMAGE_BUDGET/2026-11-20 はattempts=1。POST_MEDIA画像1枚、JPEG122,644 bytes、S3実データのSHA-256一致。通常画像の使用記録は実行前後で完全不変（過去検証分を含む5回）。通常画像予算を消費しないことを実通信で確認。
- この成功により本日分は完了。以降の毎時起動は同日公開済みとして生成しない。翌日9時から新しい日付の枠で処理する。
- 単発Scheduleは完了後自動削除済み（ResourceNotFound確認）。定期のdaily-blog Scheduleは引き続き有効。
- 既存iOSの記事・画像取得形式は維持。今回の新記事の実機目視は行っていない。サムネイルとヘッダーを同じ1枚で表示する既存実機検証は前回記録参照。
- Simulator/XCTest未実行、テスト端末作成0・削除0、XCTestDevices残容量12KB。既存アプリ・DB・DerivedData削除なし。

最終確認時、別作業のAPI限定更新（ApiCodeKey 5f599a3e…）が完了していた。今回のWorker CodeKey 91fd9b4f…とhash一致、日次ScheduleのENABLED/JST設定、スタックUPDATE_COMPLETEは保持されていることを再確認した。
