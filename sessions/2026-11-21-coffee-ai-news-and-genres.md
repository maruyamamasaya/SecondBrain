# コーヒー・AI情報担当とジャンル別一覧

- Project ContextはMATCH。Git root、CURRENT、AGENTS、TERMINOLOGY、CODEMAP、TESTING、OPERATIONS、公式ニュース・専門検索の設計判断を確認。開始前から多数の未コミット変更があり、それらを保持。
- コーヒー抽出担当「珈琲抽出室のしずく」、文化・研究コラム担当「珈琲コラムのこはく」、AIモデル担当「あかり」、開発・エージェント担当「りつ」、研究担当「せな」の登録スクリプトを追加。固定UUID・公式ドメイン検索・日本語要約・日付／出典・未確認時の抑制を設定。画像生成はOFF。人物・フォロー・人数を同じtransactionで追加し、再実行では編集済み人物を保持する。
- 登録済み50人から5人を追加できるよう、実装上限を60人へ拡張。API・復元・既存登録スクリプトを同じMAX_PERSONASへ統一。最大1,000人の目標仕様を実装済みとは扱わない。
- OpenAI、Google DeepMind、Hugging Face、NVIDIA開発者公式RSSを追加。各6時間間隔、最新8件、生成参照最大2件・各500文字、既存全体生成予算を維持。4配信とも実HTTP取得・既存parserで最近の記事8件を確認。DeepMindはidentity指定でもgzipのため、圧縮時・展開後とも5MB上限を適用。
- WebはAIカードにジャンルタグ、すべて表示／ジャンル別と検索の複合絞り込み、表示件数を追加。人物編集の参照・画像設定と公開配信先をdetails/summaryで開閉。iPhoneのAI一覧もジャンルPicker・検索・人物ごとのDisclosureGroup、AWS設定一覧にもジャンルフィルターを追加。
- ジャンルは名前・担当・公開検索語から自動分類。複数分類可能、該当なしは日常・会話。ユーザーが任意タグを編集する機能・保存schema変更ではない。iPhoneの直接OpenAI会話で外部検索を強制する機能は従来どおり未実装。新担当の自動投稿とAWS Web会話は既存の外部検索経路を使う。
- backend全173件、追加後の復元境界8件、Web45件成功。gzip展開上限、50→55人、冪等性、フォロー競合時rollback、ジャンル＋検索を確認。指定iPhone17e Simulator向けbuild成功。外部AIの有料生成は未実施。実画面の目視・実機導入は未実施。
- AWS secondbrain-deployerの資格情報が期限切れで、本番の読み取り段階で停止。人物登録・API/Worker/Web配布は未実施。ユーザーへaws loginを依頼済み。自動承認審査による拒否ではない。
- Simulatorテストは実行せず、テスト端末作成0・削除0、XCTestDevices残量12KB。既存アプリ・データの初期化なし。

## 活用実験係・週次ニュースと本番反映

- 追加依頼により「AI活用ラボのひな」を6人目へ追加。公式ガイドから必要プラン・短い入力例・結果の確認観点を伝え、未実行は試し方の提案と明記。登録スクリプトは既存人物を上書きしない。
- weekly_news.pyで直近7日の公式配信を候補に、重複URL／見出し・期間外・未来・許可外host・期限切れを除外。モデルの選択IDを取得済み候補へ解決し、別々の3ニュースと原文URL・発表日・確認日時を保持。3件不足・適切な選択なしでは見送り。最新8件×4配信のsnapshotからの選定で、全記事を7日間蓄積する機能ではない。
- 日曜20時Asia/TokyoのWeeklyNewsScheduleを追加。JOBSの週単位キー・共通lease・既存DAILY試行数・月額予算を使う。同時刻の通常投稿／ブログは週次担当が有効・フォロー中なら枠を譲る。失敗は消費・自動再試行なし。解除・設定変更を保存直前のtransactionでも拒否。初回予定は2026-11-22 20:00、実際の週次生成は未到来で未確認。
- AWS配布profileは2段のAssumeRoleだったため、元のdiagram-design-system-signinでaws loginを実行。Chromeのパスキー本人確認完了後に配布を再開。ログイン済みtoken・callback URL・秘密値は文書へ記録しない。
- 本番API・Worker・Webをgitignore対象の.local/coffee-ai-beforeへ退避。API差分は今回分のみ。Workerには他の未配布差分があるため、本番ZIPへ人数上限・週次処理・公開配信だけを適用し、それ以外を保持。.local/coffee-ai-releaseの配布物を本番基準として保全。
- 本番templateを基準にWeeklyNewsScheduleだけ追加し、CodeKey／ApiCodeKeyを検証済みZIPへ変更。既存resource定義の変更は0件。Change Setに出た既存Scheduler・Role・IntegrationのModifyはLambda ARNのDynamic再評価。実行後UPDATE_COMPLETE、LambdaのCodeSha256は両方一致。
- 人物・フォロー・カウンターのtransactionで50→56人、6人それぞれの保存・外部検索・フォローをGetItemで確認。既存人物を変更・削除しない。新6人の画像生成はOFF、通常アイコンは頭文字表示。
- Web3ファイルを配置しCDN invalidation。実画面で56人、コーヒー3人（既存喫茶スミを含む）、ジャンル＋検索で実験係1人、人物設定のdetailsを確認。Mrs. GREEN APPLEがApple技術へ分類される誤判定も修正。スクリーンショットは/private/tmp/secondbrain-ai-practice-production.jpg。
- 管理Webの「更新を確認」で本番の公式4配信それぞれ取得成功・8件・2026-11-21 10:35:48 JST確認。全28配信のうち新しい情報あり27件。外部AI生成・週次の時刻偽装テストは行わない。
- backend全182件、その後の最終週次11件・Web45件・cfn-lint成功。本番基準のWorker ZIPでも週次11件＋公開配信10件成功。Vespera向け最終buildと上書き導入成功。起動要求は端末ロックで拒否、実機表示・通常同期の確認は未実施。初期化なし。XCTestDevices作成0・削除0、残量12KB。
