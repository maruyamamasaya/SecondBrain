# タイムライン30件と画像待機列

- Project Context: MATCH。Git root、CURRENT／AGENTS／TERMINOLOGY／CODEMAP／TESTINGと関連実装・既存テストを確認。既存の多数の未コミット変更を保持。
- ThoughtTimelineの標準を50件から30件へ変更。ホームとメンション履歴の末尾を明示的な30件追加ボタンにし、取得中だけProgressViewを表示する。既存の背景取得・排他・失敗時再試行を維持。追加後も読み込み済み投稿は保持するため、累積表示数を30件に制限する実装ではない。実機のカクつき解消は未確認。
- クラウド画像取得はpending.prefix(8)だけを毎回試していたため、先頭の失敗が継続すると後続が滞留し得た。待機snapshot全体を順番に試し、既存のSHA検証・成功分削除・失敗分保持を維持。公式ニュースの参照画像表示は既存経路を維持、任意サイトの画像転載は追加していない。
- 本番AWSを読み取りのみ確認。WorkerはTimeout=240、MemorySize=256、Active。画像APIのurlopen timeoutは90秒。24時間画像枠には確認時点で5試行が残り、現行4試行上限では新規生成を止める状態。これだけで過去画像の失敗を断定しない。
- DynamoDB Query、CloudWatch FilterLogEvents／GetMetricStatisticsは既存IAMに許可がなく拒否。権限変更なし。Lambdaタイムアウトの有無・発生率は未確認。生成・本番設定変更・配布なし。
- Coreの30件ページング／読込件数維持／SQLite同一日時cursorの3件成功。指定Simulator UDIDの既存端末を確認し、/private/tmp/secondbrain-reply-derivedを再利用してxcodebuild build成功。UIテスト・実機操作なし。
- テスト端末作成0件／削除0件、XCTestDevices残容量12KB。git diff --checkを実行。
