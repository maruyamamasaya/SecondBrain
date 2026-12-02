# 出力上限到達時の診断・限定再試行

ユーザー指定「上限到達時に最大2倍で1回再試行」に対応。SecondBrainとしてMATCH、Git root・CURRENT・CODEMAP・TESTING・OPERATIONSと共通API呼出し／診断／予算／テストを確認。

既存のJSON Schemaとusage診断を保持し、AWS共通生成に出力上限未完了時だけ2倍で1回の再試行を追加。各試行で予算予約・精算を実施。requestId、試行番号、初期上限、失敗元を診断へ追加。通信・形式・予算・精算失敗は再送しない。入力・本文・秘密情報は記録しない。端末の直接APIと管理画面は対象外。本番未配布、実有料API未使用。

検証: test_ai_generation.py 11件成功。月額予算10件・週次ニュースの回帰も成功。Xcode／Simulator不使用、テスト端末作成削除0、XCTestDevices容量未計測。

## 実API検証と本番候補（追記）

本人から実OpenAI APIの使用許可を受け、最新本番Workerの候補でResponses API（設定model gpt-5.6-luna）を実行。初回の通常確認は256枠で177 token、別の短文確認は1024枠で21 tokenで成功。上限再現用は128枠でincomplete/max_output_tokens、初回output128／reasoning0、その後256枠の再試行でcompleted、output195／reasoning16。body230文字のJSON解析成功。同一requestId・attempt1/2・各指定上限・実usageを本番AI_DIAGNOSTICSへ保存。既存月次予算予約・精算を使用し、条件付きWorker leaseを取得してfinallyで解放。検証用投稿の公開なし。合計実API4呼出し。

最新本番APIにはai_generationがなく、旧応答形式・検索上限1200が残っていた。Workerは既存診断版。APIへai_generation追加とserviceの共通生成境界・検索上限のみを統合し、Workerはai_generationだけを更新する候補を作成。別配布の並行更新を検知して停止後に再準備し、他のファイルは最新ZIPを保持。候補API／Workerの診断各11件成功、候補API回帰76件、Worker月次予算10件成功。

CloudFormation変更セット`output-limit-5ba15e9a4fbf`はCREATE_COMPLETE／AVAILABLE、未実行。実行前の自動承認レビューが「実装・検証の許可はあるが、本番更新への明確な承認がない」として拒否。回避せず本人へ本番適用の承認を依頼。候補・本番退避・診断根拠・検証ログは`CloudBackend/.local/output-limit-release/`。API key・本文は診断へ保存せず、秘密値を出力しない。

## 本番適用完了

ユーザーの「いいよ」で本番適用を明示承認。旧変更セットは別スタック更新後にOBSOLETEとなっており、未適用のまま最新本番から再準備。両候補の診断各11件を再確認し、新変更セット`output-limit-f585aa163bde-194640`を作成。Code以外の表示はWorker／API ARN等に依存するDynamic再評価だけであること、対象Lambda以外に直接変更がないことを検査して実行。EXECUTE_COMPLETE／UPDATE_COMPLETE、API／WorkerともActive／Successful、両候補ZIPと本番CodeSha256一致を確認。権限不足に関する別タスクの修正は含めていない。実API検証は同じ配布対象ai_generationで既に済んでおり、配布後の追加有料生成・投稿公開は行わない。Xcode／Simulator不使用、テスト端末作成削除0。
