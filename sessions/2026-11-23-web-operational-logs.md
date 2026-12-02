# Webの簡易エラーログ・AWS日額警告

## 要求と範囲

SecondBrainの既存AWS/Web運用機能としてMATCH。Git root、CURRENT／AGENTS／TERMINOLOGY／CODEMAP／TESTING／OPERATIONS、Web React配布手順と実装を確認。本人の追加指定により、作り込みを避け、AWSサービスごとの1日10 USD目安に限定。前日UTCの保存済み費用を8 USD注意・10 USD警告とする。リアルタイムの使用量予測や新しい定期処理は追加しない。

## 実装

所有者admin APIで最大500件の既存実行履歴から失敗を取得。取得時刻・範囲・上限・過去の失敗である旨を表示。確認結果を既存非公開DocumentBucketのdocuments/operations/latest.jsonへ明示保存でき、JSONダウンロードも可能。公開bucketへログを出さない。既存API権限内で実装し、Worker／IAM／Scheduler変更なし。既存費用取得をDAILY内訳にして同じ1回の応答から月合計を計算。React既存bundleへ統合し、ログアウト時の表示破棄・古いセッションの応答無視を保持。

## 検証・反映状況

本番状態の確認時にAWS元ログインの期限切れを確認。本人の再認証完了後に配布を継続した。自動承認レビューは元profile名を別用途と判断して初回ログイン起動を拒否したが、source_profileの二段連鎖と同一account、およびOPERATIONSの既存手順を読み取りで照合して再申請し、起動は許可された。拒否を迂回せず関連性を立証した。

iOS／Simulator不使用。XCTestDevices作成・削除0。commit／pushなし。

## 配布・実動確認

最新本番ZIPからservice.pyのrouteだけを追加し、costs.pyのDAILY集計とoperational_logs.pyを含むAPI候補を作成。3ファイル以外を保持し、Codeのみ変更セットを実行。UPDATE_COMPLETE／Active／Successful・候補SHA一致。Worker・IAM・Scheduler変更なし。

最新本番WebのHTML／app.js／views.jsを退避。既存Reactの再buildは、先行作業のHTMLに200件・bundleには12件と残るYouTube入力ラベル1か所以外が完全一致。今回の配布では既存bundleのラベルを保持し、この別件を修正しない。2ファイルのみETag条件付き更新し、S3候補一致・CloudFront Completed。

バックエンド全体の回帰成功、費用・ログ・既存観測12件成功。本番候補moduleを先にimportしたAPI9件成功。Webローカル既存表示・操作15件、新警告2件成功、本番候補のReact表示・警告11件成功。初回の候補Webテストは既存workspace.js未取得による失敗で、同ファイルを本番から読み取って補完後に成功。配布対象には含めない。

正規ログイン済みChromeで500件中30失敗の表示とS3保存を確認。今回の明示的な費用確認として既存ボタンから1回取得し、23:33:14 JSTの費用cacheと前日2026-11-22 UTCの「8 USD以上のサービスなし」を確認。23:33:49 JSTに日別費用を含むJSONを再保存。自動の費用照会・生成は起動しない。画面証跡はCloudBackend/.local/operational-logs-release/web-proof.jpg。

最後にS3実オブジェクトを読み取り、23:33:49 JST・履歴500件／失敗30件・許可フィールドのみ・AES256を照合。費用cacheはstate=ok・日別23期間・23:33:14 JST。Workerの観測moduleは既存本番とbyte一致。git diff --check成功。

後続の本人指定で日額の注意は1 USD、警告は3 USDへ変更した。現在の値と配布確認は`sessions/2026-11-23-aws-daily-warning-threshold.md`を参照。
