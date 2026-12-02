# 公開API担当への専属解説AIと時間差返信

- Project Context: MATCH。Git root、CURRENT／CODEMAP／TESTING／OPERATIONS、既存Worker・公開API生成・共有会話・iPhone同期を確認。
- 文化の標本室→文化の深層、新刊の余白→読書の思索室、音楽の系譜→音の構造室、研究の窓→研究の翻訳室の4ペアを追加。専門研究を踏まえる説明の役割であり、実在の学位・所属・研究歴を偽らない。人物なしの抽象アイコンはimagegenスキルの組み込みimage_genで各1点生成し、原本・512px JPEG・プロンプトをartifacts/persona-knowledge-commentators-20261123へ保存。
- 元投稿の保存と同じtransactionで10／15／20／25分後の返信候補を記録。既存5分Workerの管理・分野別処理後に最大1件処理し、解説担当を通常単独投稿／ブログから除外。固定ペアだけ対象、返信への再反応なし。元投稿1件1返信・解説担当JST1成功/日。全体200試行／月額予算／フォロー／排他／改訂条件を保持。
- 公開元投稿とAPI出典だけを追加Web検索へ渡し、一次資料を優先。検索と本文生成を分けてmediumで検討し、600〜1400文字を目安に仕組み・具体例・対立する見方・成立条件と限界を説明。最大4000文字。未読の本・未試聴の音源・未取得の論文本文の内容を補わない。
- POSTへparentIdと元投稿抜粋を保存。元投稿の存在と本文、両AIの有効／フォロー、設定改訂、lease所有者を保存前に検査。失敗は30分後に最大1回、成否不明の実行中断は再生成せずunconfirmedへ。待ち行列は日別partitionとTTLで管理し、DeleteItemや新しいIAM権限を要求しない。
- iPhoneのCloudPostへ任意parentIdを追加し、既存SQLiteのrepliesTo・返信生成来歴へ原子的に保存。自己参照／親不在／再取込時の親変更を拒否し、旧単独投稿を保持。schema変更なし。WebはReact／互換controllerの既存一覧に安全なテキストで返信元を表示。
- 検証: 本番候補API121件・Worker120件成功（Workerに元々ない管理API専用テスト1件はAPI側で確認）。専用12件、Web controller30件／本番候補React9件、Swift関連14件成功。既存実機向けDerivedDataを再利用したbuild成功。
- 最新本番ZIPへservice.pyの4箇所とknowledge_commentary.pyだけを統合。正式変更セットknowledge-commentary-5a6a94a75cf1はCodeのみ、置換なし、UPDATE_COMPLETE、両Lambda Active／Successful・候補SHA一致。既存人物を保持して4人・アイコン・フォローを登録し、専用設定を有効化。
- Webは本番の最新HTML／controllerを基準に返信元表示だけを統合。生成済みbundleとHTMLで異なっていた既存フォームの件数表記をそのまま保持する検証用契約から再ビルドし、変更前bundleの再現一致を確認。workspace.js／views.jsだけをIf-Matchで配布。CloudFront Completed、公開SHA一致。app.js・index.html・認証・保存controllerは配布しない。
- 直近の元投稿を4人から各1件だけ初回候補へ追加。既に元投稿から10分以上経過していたため、実時刻・本番と同じtickで追加調査と本文生成を実行。初回4返信すべて保存し、親投稿・出典・usage・履歴一致を確認。本文858〜955文字。新しい元投稿を作ったり時刻・予算・日次上限を偽装したりしない。実動結果と本文はGit対象外のCloudBackend/.local/knowledge-commentary-release/initial-results.json。
- Vesperaへの上書き導入は成功。起動はOSの端末ロックで拒否され、本人が「起動確認は後でよい」と選択したためそこで終了。端末データの初期化・削除なし、画面での返信表示は未確認。
- Simulator未使用。テスト端末フォルダ作成0・削除0、XCTestDevices残容量12KB。設計判断はDecision 0036。
