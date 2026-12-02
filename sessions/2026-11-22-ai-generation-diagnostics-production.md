# AI検索・本文生成の診断と形式対策

ユーザーの指示に基づく実装・AWS本番反映。SecondBrainとしてMATCH、Git rootとCURRENT／AGENTS／CODEMAP／TESTING／OPERATIONSを確認。秘密値を読み出して表示する操作、手動の有料生成、本人データ変更は行っていない。既存の定期生成を観測して本番確認する。

## 変更

- `ai_generation.py`を追加。検索／本文、jobId、model、要求出力上限、timeout秒、経過ms、HTTP状態、API status・非完了理由、input/output/total/reasoning/cached token数を呼び出しごとに保存。
- 既存Tableの`AI_DIAGNOSTICS#<jobId>`をQuery可能。時刻＋UUIDで同一jobの検索・本文を分離、90日TTL。開始・完了／失敗を同じ項目へ保存し、CloudWatchにも機密値を含まないイベントを出す。usage未取得はfalseで表し0と断定しない。
- HTTP状態、通信timeout、接続失敗、API応答JSON不正、生成非完了、refusal、空応答、本文JSON不正、shape不正、見送り理由不正、本文検査、検索根拠検査を区別。
- 本文はstrict JSON schema（body、skipReason）を指定。通常投稿はskipReason空文字、見送りは空本文。URL禁止・4000文字・根拠・重複検査は保持。ブログと週次も各既存形式のschemaを指定。
- 検索出力上限1200→4096、本文2048→4096／長文4096→6144、ブログ4096→8192、週次2048→4096。検索は3件・合計500文字以内を指示。推論も出力上限を消費するため余裕を確保するが、今後の上限到達が絶対にないという保証ではない。
- 週次を共通のrequest経路へ接続し、予算呼び出しの二重計上を避ける。通信timeout45／50秒、Lambda240秒、全体200試行、月次予算、lease、再試行なしは維持。
- API本文・入力・任意のproviderエラーメッセージ・秘密値は保存しない。診断保存障害は安全なログへ記録し、生成を再実行しない。予算精算の失敗でも、APIから既に取得したusageを診断に残す。

## 検証

追加診断7件成功後、MotoでDynamoDB形式の検索成功・本文失敗をQueryする検証を追加して8件成功。

ローカルBackend全244件は243成功・既存1失敗。`test_music_tv_persona.test_full_catalog_stops_before_creating_persona`が人数64を上限として期待する一方、現行MAX_PERSONAS=96で不一致。今回の変更と無関係で修正は混ぜない。この全体実行はブログ／週次の追加修正前で、後続の候補検証で当該変更を検証。

最新本番ZIPから作った候補そのものにservice/domain等をbindし、Backend・診断・入力上限・月次予算・ブログ・週次・会話の122件を実行。121成功、管理フォローrouteの未配布ローカル仕様に関する既存1失敗。同じ単体テストを変更前の本番ZIPでも実行して同じ400応答の失敗を再現し、今回の回帰ではないことを確認した。生成関連の変更は成功。既存本番へ未配布のroute追加は混ぜない。

## 本番配布

最新本番Worker（15:21更新）のZIPを取得・CodeSha256一致検証。serviceのrequest／transport／call／searchの4関数、blog、weekly_news、新規ai_generationだけを適用。対象外のファイル・未配布差分は保持。API・Webは配布しない。

正式Change Set `ai-diagnostics-20261122-35adb891`を作成。UsePreviousTemplateでCodeKeyのみ変更、ほか全parameterはUsePreviousValue。WorkerのCodeだけが直接変更。Scheduler5個とScheduleRoleはWorker.Arn再評価に伴うModify表示のみで、全リソースReplacement=false、設定・周期・権限定義変更なし。直前にstack parameterとLambda CodeShaを再照合して並行変更がないことを確認して実行。

15:24:50のWorker更新後、stack UPDATE_COMPLETE、Lambda Active／Successful、配布SHA256 `35adb891516e593e4f1cad856e9942160d72f235c977fc63c73fd05a114f4088`と本番CodeSha256一致。rollback用の旧CodeKey・ZIPを非公開一時ディレクトリへ保持。

## 本番の実行確認

11/22 15:29の通常定期実行 `2026-11-22-185` を確認。DynamoDBに同一jobId・別skで検索／本文の2項目が残った。

| 段階 | API結果 | 入力token | 出力token | 内訳の推論token | 経過ms |
| --- | --- | ---: | ---: | ---: | ---: |
| 検索 | completed / HTTP200 | 12,853 | 487 | 220 | 7,820 |
| 本文 | completed / HTTP200 | 5,021 | 86 | 65 | 2,106 |

両方とも上限4096、usageAvailable=true、cached_tokens=0。推論tokenは出力tokenの内訳であり合計へ二重加算しない。本番モデルgpt-5.6-lunaがstrict JSON schemaを受理し、本文解析・見送り理由検査も通過してJOBSは15:29:17にskipped / skip_repeated_topicで完了。これは生成エラーでなく新しい話題がない正常な見送り。投稿の余分な保存や手動再生成なし。CloudWatchにも両段階の開始・完了4イベントを確認。

15:24のai_output_limitは新コード反映前なので対策後の失敗と混同しない。対策後の実API成功とDynamoDB／CloudWatch保存は確認済み。HTTP／timeout／出力上限／JSON不正の失敗分岐は隔離テストで確認し、本番では故意の失敗を起こしていない。全担当の巡回・ブログ／週次の本番生成がすべて成功することまでは今回確認していない。

## 根拠

`/private/tmp/sb-ai-diagnostics-release/`のmanifest、ZIP前後、関数diff、候補テスト／変更前再現ログ、変更セット詳細、本番SHA照合、live-evidenceを使用。署名URL・設定を含み得るAWS GetFunction応答と中間JSONはGitへ追加しない。

仕様は[Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create)、[Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses)を公式資料で確認。入力・推論・本文の実際の内容は保存せず、数値と有限の状態分類だけを診断する。

iOS／Xcode／Simulator不使用、テスト端末作成・削除0、XCTestDevices容量未計測。
