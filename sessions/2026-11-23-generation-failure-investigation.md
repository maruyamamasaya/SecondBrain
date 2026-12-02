# 自動投稿の失敗・見送り・停止位置を調査

## 範囲

SecondBrainの既存自動投稿調査としてMATCH。Git root、CURRENT／AGENTS／CODEMAP／TESTING／OPERATIONS、Decision 0029と直近の配布記録を確認。AWS本番のメタデータ、稼働ZIP、Workerの既存IAM policyとCloudWatchを読み取り照合。生成上限・頻度・IAM・投稿データは変更しない。検証用の有料AI呼出し・架空投稿なし。

## 本番実績（2026-11-23 19:31 JST取得）

JST本日分（UTC前日15:00以降）のJOBSは145件。posted45／skipped83／failed16／article1。DAILYは144試行・45成功、上限200。ブログは別枠。現存POSTSは30件。成功履歴のうち15件は既に削除したAIのもので、消去後もJOBS／当日カウンターが残る。成功45を現存45と説明しない。

見送り83件は同じ参照44、話題重複30、根拠不足4、適合動画なし3、新しい話題なし2。失敗16件はミオのClientError14、外部検索の利用可能な出典なし1、YouTubeのTypeError1。200枠への到達が今回の停止原因ではない。

17:35以降〜19:31は報告failed14と天気bot posted2。通常担当の新しい保存は0。失敗した報告14実行に対応するAI診断24件はいずれもHTTP200。本文APIの成功と投稿保存成功を区別する。

## 確認した原因

- 稼働domain_workflow.pyはローカルと一致。報告保存transactionにDOMAIN_REPORT_PENDINGのDeleteがあり、WorkerのpolicyにはDeleteItemがない。指示完了にもDOMAIN_ACTIVE#分野／DOMAIN_TOPIC_OWNERのDeleteがある。
- 変更報告の保存に失敗するとpendingが残り、毎時報告も成功記録がないため再び優先される。tickがcoordinationHandledを返すため通常担当へ進まない。同じ報告の生成費用・試行を繰り返す構造。
- 既存ログはClientError／TypeErrorへ集約され、捕捉後のAWSエラーコード・保存位置が残らない。過去の例外スタックの完全な復元はできない。
- 実YouTubeキャッシュ67チャンネル・数値を含む動画70件から、DynamoDBのDecimalのviewCountがbuild_promptのJSON化でTypeErrorを起こすことをAI非呼出しで再現。整数への正規化で通ることを確認。14:54の過去例外スタック自体は未記録のため同一原因と断定しない。

## 実装

- worker_observabilityを追加し、予約前の早期終了も含むworker_started／worker_completedを記録。
- worker_failureにphase／jobId／AWSコード／HTTP状態／ファイル名・関数・行を記録。transactionには操作番号・種別・partition・取消コード。本文・入力・例外message・Item値・秘密値は出力しない。
- 通常処理、担当指示、報告の事実収集／分析／保存段階を識別。ログ失敗で生成や保存を再実行しない。
- YouTube共有キャッシュの再生数を公開API経路と同じintへ戻す。共有キャッシュ原本は変更しない。
- TESTING／OPERATIONS／CODEMAPを追記。

## 検証と配布

観測追加の最新本番ZIP候補119件中114件成功。5件は変更前本番でも同じ失敗を再現（未配布AI再試行テスト4件、既存のadmin follow route1件）。今回の観測4件・分野別指示・天気・事前見送りを含む関連テストは成功。YouTube関連14件成功。

最新本番から観測の3ファイルだけを反映したWorkerを、正式Codeのみの変更セットで配布。UPDATE_COMPLETE／Active／Successful／候補SHA一致。IAM・API・設定変更なし。後続のYouTube修正候補と自然定期ログの確認結果は下記へ追記する。

資料と取得scriptはGit対象外の`.local/generation-audit-20261123/`。投稿本文を証跡へ保存しない。iOS／Simulator／XCTestDevices不使用・作成削除0。

## 追加の確認

- 失敗報告14件のAI診断24件は全てoutcome=completed、HTTP200。入力403,105／出力11,956 tokens。金額の推測換算はしない。投稿保存失敗後の再生成で消費している。
- 19:39の自然定期実行でworker_started／worker_failure／worker_completedを確認。JOBS重複とDOMAIN_REPORT_CLAIMの条件失敗を操作番号で識別し、最終state=duplicate_or_limit・coordinationHandled=trueにより通常投稿へ進まないことを確認。予約競合のログを権限エラーと混同しない。
- YouTube修正の最新本番候補はyoutube_discovery.pyの1ファイルのみ。関連42件全件成功。正式Worker Code-only変更セットで反映。
- 検討用の最小IAM statementを`.local/generation-audit-20261123/iam-proposal-not-applied.json`へ保存。WorkerにDOMAIN_REPORT_PENDING、DOMAIN_ACTIVE#*、DOMAIN_TOPIC_OWNERのみのDeleteItemを提案するもので、未適用。前作業で同権限変更が自動承認レビューに拒否された記録があり、この調査では権限を変更しない。

## 権限修復の承認と原因確定

- 本人が「限定した権限追加と復旧確認を進める」と明示承認。以後、管理レコード3領域に限定したDeleteItem追加と自然定期での復旧確認を実施する。
- 19:44:29 JSTの自然定期ログで、job236のreport_commitがAccessDeniedExceptionで失敗と確定。直前のtransaction_commitにはDOMAIN_REPORT_PENDINGのDelete（操作9）があり、他の操作は既存権限内。本文生成は完了済み。予約のConditionalCheckFailedと実際の権限拒否を区別できた。
- ローカルinfraも同じ限定statementを追加。投稿・資料・人物・SYSTEM・指示履歴・報告履歴への削除は許可しない。Infra3件成功。最新本番templateにWorkerRoleのPoliciesだけの差分を作成し、Lambda Codeや他の資源は保持する。

## 配布結果・予約の扱い

- 観測3ファイル・YouTube型変換1ファイルのCode-only配布と、WorkerRoleだけの限定IAM配布はすべてUPDATE_COMPLETE。Lambda Active／Successful、各時点の候補SHA一致。IAMは最新templateと候補一致。
- 19:49は修正前に作成されたDOMAIN_REPORT_CLAIMのleaseUntil（19:49:16）より早く到着し、予約transactionがConditionalCheckFailed。JOBS作成・DAILY加算はrollbackされ、有料AI呼出しなし。自然な期限切れを待ち、既存予約の手動リセットや試験投稿は行わない。

## 自然定期での報告保存復旧

- 19:54:21 JST、job238のミオ定例報告がpostedで保存。AI分析completed、現存POSTSとDOMAIN_REPORTSのID一致、19時の成功marker進行、DOMAIN_REPORT_PENDINGが1→0と確認。本文の試験出力なし。
- 本調査と並行して19:50にweather_testの別作業の投稿を検知。本タスクからの手動生成ではなく、自然復旧の証拠として数えない。保持して変更しない。
- 実WorkerRoleのinline policyも読み取り、DeleteItemが承認済み3領域・対象Table限定であることを照合した。

## 後続通常枠の確認・完了範囲

- 19:59:05〜19:59:17 JST、job239が「アニメ制作ノートのあや」の通常担当処理へ進み、skip_insufficient_sourcesで正常見送り。報告の繰返しに塞がれる状態から復帰した。JOBS・CloudWatchのstate=skipped／coordinationHandled=falseを照合。
- 19:54の報告保存成功とpending0、19:59の通常担当復帰まで確認。19:59の見送りを投稿保存成功とは説明しない。復旧確認中に通常担当の新しい本文が公開されたことや、今後すべての根拠不足・重複判断が適切であることは未検証。
- 日次上限200・通常頻度・本人／既存投稿を保持。管理3領域以外の削除権限追加なし。IAM修正は本人の明示承認後に適用済み。過去の自動承認拒否は本タスクの未解決blockerではない。
- 観測候補119件の114成功／本番でも再現する既存5件、最終型変換候補42成功、Infra3成功。iOS／Simulator／XCTestDevices不使用・端末作成削除0。commit／pushなし。
