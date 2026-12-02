# 残課題修正の配布（2026-11-22）

## 対象と方針

本人の「デプロイまでお願い」に従い、前4回と一括修正のiOS／API／Worker／Web差分を配布。テスト延期を継続し、ビルド・構文・配布hashの照合だけを実施。既存の未commit差分は保持し、commit／pushなし。

## iPhone

既存Vespera（iPhone 17e）をUDID指定してDebug build成功。既存アプリへ上書き導入し、テスト引数なしの通常起動成功（PID 3583）。アプリや保存データの削除・初期化なし。画面操作・実iCloud・復元失敗等の動作検証は未実施。buildログは`/private/tmp/secondbrain-backlog-device-build.log`。

## AWS API／Worker

secondbrain-personalの直前本番ZIPとCloudFormation参照を照合してから最小差分を作成。APIは予算予約前の入力検査とヘッダー監査のtransaction化、Workerは入力上限と送信前検査を反映。直前本番の美術・YouTube・Learnleaf等は保持。

変更セットはApiFunction／WorkerのCode.S3Keyだけ、Replacement=False。DB・IAM・認証・Scheduler変更なし。UPDATE_COMPLETE、両LambdaのLastUpdateStatus=Successful、コードSHA一致を確認。

- API: `HyPCSmVhDayWhfRSKtF/RA8v4PiY8/DhL77onbKVnB4=`
- Worker: `QiIF1CpkiCZUnwwFoOJJf81KTWAmdlXQcckxtXgqUCo=`

OPS-01のartifact参照照合とAPI-01のWorker反映を実施。管理PUT／app GETの実行や権限境界、予算境界テストは後日。

AWS認証期限切れに対して再ログインを実施。当初別名profileのログインが自動承認レビューで拒否されたが、secondbrain-deployerのsource_profileチェーンであることをread-only確認し、根拠付き再実行が承認された。本人のパスキー認証完了後、対象account／roleを再照合。認証情報は記録しない。

## Web

直前のS3を基準に5ファイルへ限定して構成。auth.js／user-profiles.jsと、app.js／workspace.jsの認証世代・操作制御・投稿保存・フォロー保護、index.htmlの案内とscript版参照を反映。reading.js／学習bundle／設定／CSSは配布対象外。

初回の全ETag事前照合でworkspace.jsの並行更新を検出し、1ファイルも書かず停止。最新S3を再取得して、詳細表示連携・プロフィール検索・入力中投稿を保護するdiscussPost導線等を保持した候補へ再構成。4 JSのnode --check成功。全5ファイルをIf-Match付きで配布し、S3本体とのバイト一致を確認。

CloudFront invalidation `IL6QVVJ0H7N9867H12LJ2CDUN` はCompleted。公開CDNの5ファイルすべてが候補SHAと一致。Webは https://d21p2t01zzan3k.cloudfront.net/index.html 。ブラウザ上の画面操作は未確認。

## 未実施と保管

unit／integration／E2E／XCUITestは未実施。生成・実データ変更による確認なし。88課題の全解決を意味しない。実行検証・複数利用者等の設計項目・保守項目は残る。

配布元ZIP、旧S3、候補、変更セット、配布結果、照合manifestは`/private/tmp/secondbrain-backlog-release`。一時領域なので恒久保存を保証しない。テスト端末作成0／削除0、XCTestDevicesは12 KB。既存Simulator／DerivedDataを削除せず。
