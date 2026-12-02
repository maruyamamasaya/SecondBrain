# タグ別一覧・次週プラン生成準備の背景化

## 対応

SecondBrainの実機不要の残課題としてP1 PERF-06、タグ一覧の性能を対応。実機への配布・操作、外部AI通信、AWS変更は行わない。

- 次週プラン候補の生成を既存backgroundGenerationへ移した。prompt準備・JSON応答処理・使用量のSQLite保存を背景実行し、取消を伝播。取消を通常の生成失敗として表示しない。
- タグ別投稿一覧のDB取得、ジャンル配下の話題集約・ID重複排除・日時順ソート、投稿者／タグ／メンション／返信先／写真有無を背景で取得する。メタデータは共通の一括取得を使用。
- View.taskで読込を開始。取消・別の取得・タグ更新と競合する古い結果を反映しない。読込中／失敗／該当なしを分け、再読込ボタンとpull-to-refreshを追加。
- 並行作業で追加されたThoughtDatabaseStartup.swiftがXcode未登録でアプリbuildが失敗したため、Core targetの参照とSourcesへ登録。機能本体はこの作業で変更していない。
- タグUI test初回は投稿ボタンの存在確認後のtapがhit point {-1,-1}となり投稿画面へ進めなかった。既存helperに操作可能になるまでの条件待ちを加えた。
- 課題表のPERF-QA-09の重複を整理。次週プランは09、ナレッジ操作は10。過去セッションの記録は対象名との対応を課題表に明記した。

## 検証と保留

週間振り返りの既存Core4件成功。ログ `/private/tmp/secondbrain-weekly-draft-regression.log`。

タグ追加→ホーム表示→タグ一覧→投稿詳細の指定Simulator UI testで背景取得を検証。ログ `/private/tmp/secondbrain-tag-loading-final.log`。Simulatorは既存iPhone 17e／iOS 26.5／EB3A49ED-6553-4D7E-B933-387951643EABを使用し、並列テストは無効。

実機の切替・タグ編集／削除との競合・失敗と再試行はPERF-QA-05、次週プラン生成取消と使用量記録はPERF-QA-09へ残す。実機性能改善率は未測定。

最終UI test成功（アプリbuildを含む）。project.pbxprojのplutilとgit diff --check成功。XCTestDevicesは前後12KB、UUIDフォルダ作成0／削除0。既存Simulatorのデータは初期化していない。
