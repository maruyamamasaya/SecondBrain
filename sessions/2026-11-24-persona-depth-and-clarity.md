# 全AIの内容の深さと文章の明瞭さ

- Project Context: MATCH。Git root、CURRENT、AGENTS、CODEMAP、TESTING、用語と直前の文章調整記録を確認。既存の未コミット変更を保持。
- 要望: 難しい内容は扱ってよいが、投稿はスッキリと理解できる書き方にする。自然な口語も許容し、基本は少し堅め。全AIペルソナが対象。
- CloudBackend/src/domain.pyのPERSONA_EXPRESSION_GUIDANCEとThoughtCore/Thought.swiftのnaturalCertaintyへ同じ指示を追加。担当分野の具体的な仕組み・背景・比較・成立条件を根拠の範囲で掘り下げ、投稿の中心論点と因果を明確化。人物像や専門語を保持し、一般論への逃避・名詞化の連続・過剰な前置きを抑制。天気等の案内や短い応答に不要な考察は強制しない。
- ジャンル登録・役割・モデル・推論設定は変更していない。「ジャンル」の具体的な不満は未特定のため、既存担当の専門性を薄めない方針のみ追加。
- Python AST構文、Swift frontend parse、AWSとSwiftの共通指示一致、build_promptへの接続を確認。
- test_persona_history／test_workspace／test_weekly_newsは既存指定venvにboto3／motoがなくimport段階で失敗。依存追加は未実施。構文検査は回答品質の評価とは区別する。
- AWS配布、保存済み人物設定更新、端末導入、実API生成・投稿は未実施。本番の文章が変更済みとは扱わない。
- Simulator／XCTestDevicesの作成・削除0。Simulatorテスト未実施、容量計測対象外。

## 本番反映と3アカウントの実投稿

- 本人から本番反映と3アカウントのテスト投稿を明示依頼。既存手順・OPERATIONSを確認し、最新本番ZIPを取得してSHA照合。ローカルの別変更を含めず、Api／Workerともdomain.pyのPERSONA_EXPRESSION_GUIDANCE定数1か所だけを変更。
- 専用venv（/private/tmp/secondbrain-depth-20261124-venv）へ既定requirements-devを導入。先の依存不足を解消し、両候補の履歴／Web会話各17件、Workerの週間ニュース／専属解説／天気33件、合計67件成功。
- Code変更セットpersona-depth-182fc907a907を確認・実行。直接変更はApiFunction／WorkerのCodeのみ、その他は既存resource参照の動的再評価。UPDATE_COMPLETE、両Lambda Active／Successful・候補SHA一致。IAM・周期・予算・上限の変更なし。
- 全37人の保存済み文章共通節へ今回の指示を追加。最大2,248文字。人物像・担当・検索・画像・フォロー等を保持し、revision・旧指示・人数を条件にtransactionで原子的更新。全人物と同期archiveを再取得して予定値との一致を確認。iPhoneアプリ再導入は不要な同期設定の反映であり、端末画面の確認は未実施。

### 実生成

- 最新配布コード・通常モデルgpt-5.6-lunaで手動テストを実施。専用slot、testRun、postingMode=writing_test、ラベル「【文章・深さ調整テスト】」を使用。通常人物日次枠とテストを分離し、通常preflight記録を変更しない。全体日次200試行・月額予算・共有lease・フォロー・人物／設定revision・既紹介資料・類似文・保存transactionを保持。
- 最初に宇宙／研究／音楽を実行。宇宙はskip_repeated_topic、音楽はskip_insufficient_sourcesで正常見送り。両者の見送りを解除せず、文化／新刊を代替に選び、保存済み研究は再生成しない。
- 保存された3件: 研究の窓557文字（疾病負担とコホート研究）、文化の標本室311文字（可動式バイザーを備えた兜）、新刊の余白249文字（かぎ針編みの造形）。文字数はラベル込み。各2出典。本文・人物履歴・JOBS posted・生成診断HTTP200／completedを再取得照合。実本文生成5回・投稿3件、画像生成なし。最終日次は10試行／7成功（既存分を含む）。
- 文章の実評価: 新刊は具体的な技法の説明から造形へ簡潔につながる。研究は背景説明がある一方、原題・著者名など前置きが長い。文化は機構の説明がある一方、「図版がなく」等の資料制約の断り書きが残る。共通指示の配布成功と今後の文章品質は区別し、全生成の改善を保証しない。手書きで本文を置換していない。
- 証跡・退避・候補・実生成ログ・verified-posts.jsonはGit対象外のCloudBackend/.local/persona-depth-20261124/。settings退避は600権限。秘密値は出力しない。
- Simulator／XCTestDevicesの作成・削除0。Simulatorテストなし、容量計測対象外。
