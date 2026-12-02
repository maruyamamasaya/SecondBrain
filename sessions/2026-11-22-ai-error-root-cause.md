# AI生成失敗の原因再調査

2026-11-22、ユーザーの「タイムアウトなのか、何がどうなっているのかを確認」に対応。本番Worker ZIPをLambda GetFunctionの署名付きURLから取得しCodeSha256一致を検証（LastModified 09:52 JST）。旧配布退避コード、実行履歴、09:09のCloudWatchログを照合。AWS書込・手動生成・本番配布なし。Project ContextはMATCH。

## 確定した原因分類

最新644実行記録：posted405、skipped220、failed14、article4、repeated1。失敗は出力上限4、旧「AI生成が完了しませんでした」8、形式不正2。前回の11失敗から追加3件はすべてai_output_limit。最新の定期処理は15:14完了。

### 出力上限4件

OpenAIのResponses APIからJSON応答が返り、statusがcompleted以外、incomplete_details.reasonがmax_output_tokensだった場合だけ本番コードがai_output_limitを保存する。したがってHTTP接続timeoutやLambda timeoutではない。09:09のJOBS所要13.347秒、CloudWatch REPORTの実行13.64578秒・最大使用メモリ106MB/256MB、START→END→REPORTで通常終了。240秒のLambda制限とは無関係。

本番の設定値は外部検索1200出力トークン・通信timeout45秒、本文2048または長文指定4096・通信timeout50秒。reasoning effort=low。**失敗時の呼出種別、上限値、usage、reasoning token数を保存していないため、4件のそれぞれが1200/2048/4096のどこに達したか、推論部分と出力本文のどちらがどれだけ消費したかは確定不可。**「本文が4000文字を超えた」「検索1200が確実な原因」などとは断定できない。

09:09担当は外部検索ONで、同じ担当は前日も3回旧包括エラーとなっている。外部検索→根拠検査→本文生成の順だが、段階情報がないため同一原因だったと断定しない。

### 旧包括エラー8件

旧配布退避`/private/tmp/secondbrain-media-cost-deploy/worker-service.py`のrequest_openaiを確認。urlopen後にjson.loadが成功し、data.status != completedで「AI生成が完了しませんでした」を送出。HTTPErrorは別のHTTP状態付きコード、URLError／TimeoutErrorは「AI接続がタイムアウトまたは失敗しました」として区別していた。

したがって、この8件はAPI応答を受け取った後の生成非完了であり、コード上は通信timeoutの経路ではない。各JOBS所要12.962〜16.620秒。旧コードはstatus具体値・incomplete_details・errorを破棄し、本文検索の区別も保存しなかった。8件を出力上限、安全判定、その他の非完了へ分解する証拠は残っていない。退避コードは現存する旧配布物であり、全8時点のLambda CodeShaを個別復元したわけではない。本番更新後は理由別コードへ改善済み。

### 形式不正2件

JOBS所要3.595秒と4.280秒。parse_generatedのjson.loads失敗、またはJSONがobjectでない／bodyキー欠落で同一エラーを保存する。つまり生成結果をアプリの要求形式として読めなかった処理で、タイムアウトとは異なる。旧版では空出力も同じparse_generatedに入り得るため、空応答や拒否等の可能性まで消去しない。

本番call_openaiは指示文でJSON objectを要求するが、text.format / JSON schemaによる構造化出力指定なし。解析対象の原文・解析例外位置／形式分類を保存していないので、markdown混入・空・body欠落など個別の形は復元不可。現行本番は空応答とrefusalを別コードに分類するが、JSON不正とshape不正は同じコード。

## エラーを見落とす構造

Workerは例外をcatch→JOBS.failedに保存→正常returnする。このためLambda Errors=0でも14件の生成失敗がある。先の「Lambdaのエラー0」は生成の健全性判定には使えない。

`request_openai`はsearch/bodyを予算予約には渡すが、JOBSエラーへ渡さない。予算台帳は集計・精算用で、個々の失敗診断を保持しない。store=falseでAPIへ送信するため、アプリ側に残していない応答詳細を、今回の通常読取であとから回収できる仕組みは確認できない。OpenAI管理画面の別の監視・データ保持は未調査。

## 対応に必要なこと

単にtimeout値を伸ばしても、確定した出力上限4件と形式不正2件は解決しない。

次回同種エラーを確定診断するには、生成本文やtokenを記録せず、jobId・処理段階・モデル・要求出力上限・HTTP状態・API status/incomplete reason・input/output/reasoning token数・経過時間・timeout種別・構造解析の失敗分類を保存する必要がある。usage集計への二重計上や自動再生成を起こさず、検索／本文のどちらの予算が不足かを実測してから上限と要求量を調整する。JSON schema指定は対応モデルと既存見送り形式の互換性を検証して導入する。今回の依頼は原因調査なので本番設定や生成コードは変更していない。

## 根拠と制限

本番コード：`/private/tmp/sb-worker-cause/`、GetFunction応答は`/private/tmp/sb-worker-current-function.json`（環境値・署名URLを含み得るためGitへ追加・表示しない）。JOBS最新`/private/tmp/sb-cause-jobs-current.json`、失敗時ログ`/private/tmp/sb-cause-failure-logs.json`。本文・秘密値の公開なし。コード変更なしでテスト再実行不要。Simulator／実機／Xcode未使用、テスト端末作成削除0。
