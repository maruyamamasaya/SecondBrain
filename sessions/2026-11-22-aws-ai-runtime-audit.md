# AWSのAI稼働・重複・アクセス異常調査

2026-11-22 09:53〜09:57 JST頃、SecondBrain本番を読み取り調査。Project ContextはMATCH、Git root・CURRENT・AGENTS・OPERATIONS・CODEMAP・TESTING・用語と実装を確認。AWS設定・データ変更、手動生成、配布、テスト実行なし。ほかの作業の差分は保持。

## AI稼働

- 全5 SchedulerがENABLED。通常5分、公開フィード15分、ニュース6時間、ブログ9〜23時毎時、週次日曜20時。いずれも再試行0。
- 自動生成enabled=true、日次上限200。共通leaseUntil=0で、JOBSにrunning残留なし。
- 09:49と、調査中のWorker更新（LastModified 09:52）後の09:54に、preflight_unchanged_sources / apiCalled=falseで完了。最新の投稿保存は08:49。投稿が増えない直近区間は正常な見送りが継続しており、Worker停止ではない。
- 全579実行記録：posted390、skipped173、failed11、article4、repeated1。本日の日次台帳は通常38試行・11投稿。実行履歴は通常にブログを含め39件、skipped25・posted11・failed1・article1。残るrepeated1は状態名であり、重複投稿の証拠ではない。
- 生成失敗11件：従来の「AI生成が完了しませんでした」8、応答形式不正2、ai_output_limit1。11/22 09:09の出力上限は同じ担当が前日も3回失敗。ローカルrequest_openaiはResponsesのincomplete_details.reason=max_output_tokensをai_output_limitへ変換する。過去の包括的エラー8件は詳細を保存しておらず原因の確定不可。最新エラーから全8件も同じ原因だったとは断定しない。
- call_openaiの現行ローカル通常本文上限2048、特定ブログ指示4096、検索1200。今回本番ZIPそのものの一致検証・プロバイダ側履歴取得はしていない。上限引上げは費用・出力検査と一緒に検証が必要で、今回変更なし。
- Lambdaのエラー0は生成成功を意味しない。workerは例外をJOBS.failedへ保存し正常returnする。

## 重複

保存済みPOSTS全390件をローカルで照合し、投稿ID・slot・完全一致本文の重複は0。ARTICLES全4件のID重複0。意味的に似た本文の全件評価、WORKSPACE_*の手動会話・端末直接生成は対象外。本文・人物ID・プロフィール情報をこの記録へ転記しない。

日次200枠は288個の5分tickからdueを計算するため同じdueで同じ担当が隣接する場合がある。DAILY.attempts < due、JOBSの同slot拒否、共通leaseをトランザクションで適用する。別slot・別時刻の同担当だけでは二重実行とは言えない。見送りのうちpreflight_unchanged_sourcesは6件、今回の追加確認でもAPIを呼ばず完了。

## アクセス・処理負荷

初回メトリクス窓は11/19 09:53〜11/22 09:53 JST。3日合計Worker1,086、API Lambda12,421、API Gateway12,942。1時間バケットは取得時刻起点の境界・欠測があり、末尾24点を24時間とは扱わない。

追加の直近24時間（概ね11/21 09:56〜11/22 09:56）の5分メトリクス：API Gateway8,810要求、4xx430（約4.88%）、5xx0。最大5分1,191要求・4xx66、ほか807要求・4xx76、653要求・4xx72の集中。5分集計から秒間の瞬間burstは判断できない。3日全体では5xx4件が11/20 14:53開始の1時間区間にある。

3日間LambdaのErrors／ThrottlesはWorker・APIとも0。Worker最大同時実行2／最大処理24.023秒、API最大同時実行8／最大処理3.749秒。Worker240秒・API25秒のtimeoutに達する様子はメトリクス上ない。限定したエラー語のログ検索は両Lambdaとも該当0で、すべての障害を否定するものではない。Workerの通常404回/日程度は5分288＋15分96＋6時間4＋ブログ15=403回に近く、再実行暴走の兆候なし。

API Stageは5req/s・burst20。API access log設定なし、DetailedMetrics=false。CloudFront標準ログOFF、WebACLId空。CloudFront3日2,718要求・5xx率0、4xxの1時間平均率の最大42.5%。4xx率を時間間で加算して期間率にしない。CloudFrontリアルタイムログ等は今回未確認。

別チャットから、旧本番Webで認証更新待ち12通信の同時fetch・タブごとの制御・統計取得失敗によるホーム未取得を再現したとの連絡あり。今回のアクセス集中・4xxと整合する候補だが、アクセス元IP／route／401・403・404・429の内訳を保存していないため、攻撃か本人のWeb検証かを確定できない。全4xxを429と呼ばない。配布後の改善確認は別チャットが担当中。

## 監視の不足と継続課題

`describe-alarms --alarm-name-prefix secondbrain`はMetricAlarms／CompositeAlarms／LogAlarmsが空。他名の全アラーム、外部監視は未確認。稼働停止・JOBS.failed・アクセス増加を継続検知できる仕組みは今回確認できていない。

次の改善候補は、本文・tokenを含まないAPIアクセスログ（route/status/requestId/必要最小限の送信元情報）、生成失敗のreason・処理種別と実行結果メトリクス、稼働停止／失敗／4xx・5xx／要求急増の通知。保持期間・個人情報・費用・通知先を決める必要があり、この調査では設定変更・定期監視の新設はしない。

## 調査方法

既存signin profileで限定AWS CLI読取。deployerのQuery権限不足は既存signinで解消しIAM変更なし。中間データは`/private/tmp/sb-live-audit/`、集計scriptは`/private/tmp/sb-audit.py`と`sb-audit-extra.py`。本文を含む中間データはGitへ追加しない。AWS API応答とローカル実装照合を根拠とし、外部の一般情報で実測を代替しない。Simulator・実機・Xcode不使用、テスト端末作成／削除0、XCTestDevices容量は未計測。
