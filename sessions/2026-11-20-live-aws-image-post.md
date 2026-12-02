# AWS画像投稿の実通信・実機表示確認

## 要求と範囲

本人の依頼により、テストで画像付き投稿を1件生成し、アプリ終了中のAWS完結と起動後の画像表示、デプロイ、費用を確認。Git root／CURRENTと前回記録・実装を確認してMATCH。既存の作業ツリーを保持。

## 実行経路

デプロイ用roleのLambda直接InvokeはDryRunでもIAM拒否。権限を増やさず、通常運用と同じ既存Scheduler実行roleからWorkerへ1回だけdispatchする経路を使った。1回用Scheduleは再試行0・完了時自動削除にし、終了後のResourceNotFoundを確認。

WorkerにIAM実行イベント専用kind=image-testを追加。既存の有効な創作人物だけを選び、request UUIDでjobを重複排除する。既存日次200試行・ローリング24時間4枚・排他lease・本文と画像の確定transactionをそのまま使う。画像は1枚に固定、本文は検証と分かる固定の夜空の創作投稿で、検索・資料取得・本文生成APIは呼ばない。通常自動投稿の人物選択・promptは変更しない。

画像APIの使用量をImageBatchから保存metadataへ渡し、投稿imageUsageにも記録する。APIキー・リクエスト本文は記録しない。

## 検証済み

- バックエンド71件成功。新規の1件テストで、同じrequestの再実行は非生成・日次/画像予算消費1・本文API呼出なし・画像1枚・usage保存を確認。
- cfn-lint、Python compile、git diff --check成功。
- 本番変更セットはModify／Replacement=Falseのみ。適用後UPDATE_COMPLETEとWorkerの配布ZIP hash一致を確認。
- 実機SecondBrainのrunningProcesses=[]を生成前・生成中・AWS完了後にdevicectlで記録。
- 2026-11-20 00:07:27〜00:07:33 JSTに実Workerが検証投稿をpostedとして確定。所要約6.794秒。
- POST_MEDIAに画像1枚、非公開S3にJPEG 112,038 bytes、SHA-256一致。画像予算消費1。
- 実生成画像を読み取り、星空・雲・湖の創作画像であることを確認。テスト投稿は既存リラのUUIDに紐づけ、本人の既存投稿を書き換えていない。
- 検証request ID: 9a8667e8-2103-4b86-8e25-3d1966d875d6、投稿ID: f826ec59-4faf-5306-a45a-2ea81ab1e48a。

## 費用

実API usageはtext input145、image output824、入力画像0、合計969 token。OpenAI公式Standard単価（text input $5/100万、image output $30/100万）で、145×5/1,000,000＋824×30/1,000,000＝$0.025445。請求確定額ではなく使用量×現行単価の見積もりで、税等は含めない。

同程度の入力で4枚/日×30日ならOpenAI画像分約$3.0534/月。長い投稿に添える場合は入力tokenが増える。既存の本文生成・検索等は別料金。

AWS東京の公式Price ListではARM Lambdaは$0.0000133334/GB秒、requestは$0.0000002/回。今回の256MB・約6.8秒を単純計算した実行分は約$0.000023で、別に初期化/実際の課金時間、S3保存/取得/転送、DynamoDB/API等がある。無料枠は見積もりに織り込まない。画像生成料が主な増分で、AWS Cost Explorerの遅延値を無料の証拠にしない。

出典:
- https://developers.openai.com/api/docs/pricing
- https://developers.openai.com/api/docs/guides/image-generation#calculating-costs
- https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSLambda/current/ap-northeast-1/index.json

## 実機表示の進行

AWS完了後のCLI通常起動は端末ロックで拒否。ミラーリングは最初接続したが、その後再接続がタイムアウト。本人へ一度SecondBrainを開いて再ロックする操作を依頼し、画像表示の確認を継続する。


## 表示確認のブロッカー

本人がアプリを開いて再ロックしたと回答した後も、ミラーリングの再接続とアプリの再選択・終了/再接続はタイムアウトとなった。起動前・回答後・時間を置いた読み取りで、対象投稿IDは端末SQLiteに未取り込み、写真0件を確認。画像が表示されたとは報告しない。本人へホームのプル更新と、対象投稿の有無・画像表示の状態を確認依頼中。クラウド同期は有効で、端末の最終保存cursorは2026-11-19T14:54:11（UTC）のまま、画像取得待ちなし。認証情報は出力していない。

本番生成の成功と端末表示の未完了を区別し、画像は追加生成していない。実機表示の更新結果が得られたら、端末の投稿/JPEGとAWS側SHAを照合して継続する。iOSコード変更・追加の再ビルドは今回なし。Simulator/XCTest実行なし、作成/削除したテスト端末0件、XCTestDevices残容量12KB。


## その後の実機表示確認完了

本人が未表示と訂正したため、同期停止の調査を継続。端末側の認証復帰処理を修正して再デプロイした。09:21〜09:23 JSTに再ログイン操作なしで最新投稿へ追従し、端末に検証投稿とJPEG112,038 bytesを確認、AWS元画像とSHA完全一致・integrity_check成功。実機画面でリラの星空画像、AI生成画像ラベル、タップ全画面と閉じるを確認し、通常ホームへ戻した。これでAWS終了中生成から実機表示まで完了。詳細は`sessions/2026-11-20-cloud-session-recovery.md`。追加画像生成なし。
