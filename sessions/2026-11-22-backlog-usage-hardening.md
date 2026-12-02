# 残課題の追加修正・使用履歴（2026-11-22）

## 調査と優先度

SecondBrainの残課題対応としてMATCH。最新CURRENT／課題表／CODEMAP／TESTING／用語と実装を照合。既存の多量の未commit差分と並行作業を保持し、今回は3ファイルの局所修正。テスト延期を継続。

## 変更

- P1・PERF-QA-11：AIAPIUsageRecorderの同期SQLite保存をutilityのTask.detachedへ移動。repositoryはSendable境界を使用し、保存完了をawaitする。取消後も記録を試み、保存失敗は従来どおり生成結果／元エラーに影響させない。API再送は行わない。
- P2・使用状況の正確性：API応答の取得後、finishで解析・保存・取消が失敗した場合もprovider／model／出力文字数に加えて取得済みtoken数を記録。応答取得前の失敗はtoken不明のまま。本文は履歴へ保存しない。
- P2・PERF-QA-11／DOC-01：選択期間と集計期間が一致する結果だけ表示し、期間切替後に旧結果を表示し続けない。失敗後に再取得可能にし、開始時は前回エラーを解除。「GitHubの参照資料」を「参照資料の利用」へ訂正。正常な0件は取得済み集計として表示する。

## 確認

`swiftc -frontend -parse`で変更3ファイルの構文確認成功。Coreは`CLANG_MODULE_CACHE_PATH=/private/tmp/secondbrain-backlog-module-cache SWIFTPM_MODULECACHE_OVERRIDE=/private/tmp/secondbrain-backlog-module-cache swift build --disable-sandbox --scratch-path /private/tmp/secondbrain-backlog-core-build`成功。初回は既定module cacheへのsandbox書込拒否で停止したため、cacheを一時領域へ指定し直した。既存の不要try警告あり。SwiftUIの型検査を含むアプリbuildは未実施。

関連する既存AIAPIUsageTestsの成功／失敗／取消／telemetry failureを確認したが実行していない。後日、遅い保存でもUI応答を妨げないこと、取消時の記録完了、finish失敗後のtoken保持・二重記録なし、期間切替と取得失敗／再取得を確認する。テスト追加・unit／integration／UI test・本番操作・実機導入・再配布なし。

テスト端末作成0／削除0、XCTestDevices 12 KB。既存Simulatorデータ・DerivedData削除なし。依存／DB schema／設定変更、commit／pushなし。
