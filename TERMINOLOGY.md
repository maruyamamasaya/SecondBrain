# 用語と名称の対応表

画面表示と開発文書の説明はこの表に揃える。既存のSwift型・関数・ファイル・target・DB・JSONキー・API・accessibilityIdentifier・AI向けプロンプトは改名しない。過去のsessions/・decisions/、引用、テスト入力は当時の記録として残す。

## 製品と開発資産

| 対象 | 正式名称・実在する名前 | 扱い |
| --- | --- | --- |
| 製品・アプリ表示名 | SecondBrain | 現行の製品名 |
| GitHubリポジトリ・ローカルフォルダ | SecondBrain | originの登録名も確認済み |
| Xcode project | AiTextApp.xcodeproj | 旧名を残す内部名称 |
| app target・scheme | AiTextApp | 変更しない |
| Core package | ThoughtCore | 変更しない |
| 旧名 | Thought、AiTextApp、AiTextApp_iOS | 現行製品名・機能名として新たに使わない。実在する識別子や履歴の説明では保持 |

## ログインとアプリ内アカウント（設計ルール・未実装）

| 用語 | 意味 |
| --- | --- |
| ログイン利用者 | 現実の認証・操作主体。2人以上を想定する |
| @アカウント | アプリ内の活動主体。名前・アイコン・@IDを持ち、仮想的な人間も複数存在できる |
| 共有@アカウント | 複数のログイン利用者が利用権限を持つ同じ@アカウント |
| @アカウントの切り替え | ログインを維持して活動主体を選び直すこと |

ログイン利用者と@アカウントは1対1にしない。共有・権限のルールは[0026](decisions/0026-login-identities-and-shared-handles.md)を参照。現行の単一所有者認証や内部account_idがこの設計に対応済みとは扱わない。

## 機能の対応

| 画面・説明で使う用語 | 意味 | 既存コード・旧表記 |
| --- | --- | --- |
| 投稿 | 本人またはAIの発言。本人は140文字、AIは最大4,000文字 | Thought、ツイート、思考メモ |
| タイムライン | 投稿を時系列で読む一覧。タブ名は「ホーム」 | Timeline |
| 本人の投稿 | 利用者が書いた投稿 | Human Thought |
| 投稿者 | 本人とAIを含む発言主体 | Persona、Actor（Personaのalias） |
| AI | 人物像を持つAI。開発文書で概念を詳述するときは「AIペルソナ」 | AI Persona、AIPersonaConfiguration |
| bot（定時情報） | 人格的な会話より、取得データに基づく定時案内を担当するAIアカウントのジャンル・役割 | accountRole=bot |
| 返信／続き／会話 | 他の投稿への応答／投稿の継続／関連投稿のまとまり | Reply／Continuation／Conversation |
| 引用投稿 | 元投稿の引用時点の内容を添えた独立投稿。AIは追加知識を本文へ示す | quotedPostId／quotedPost |
| メンション | @IDで相手を指定すること | Mention |
| ナレッジ | 内容を整理して管理する知識 | Knowledge、確定知識 |
| 下書き／内容の確認／承認／ナレッジに登録 | 作成途中／確認操作／確認結果／正式な知識として登録する操作。承認と登録は別段階 | Draft／Review／Approve／Promote・昇格・正式化 |
| 未確認／承認済み／登録済み／却下 | 下書きの状態。処理や遷移は従来どおり | unreviewed／approved／promoted／rejected |
| 参照資料 | AIが回答時に検索・参照する文書。モデルの追加学習を意味しない | External Brain、学習資料、学習記事（資料機能を指す場合） |
| GitHubの参照資料 | 旧GitHub連携の設定・同期。iCloud／AWSと区別する | 外部ブレイン、ExternalBrainManager |
| あなたについての記憶 | 本人が確認した好みや事情などの情報 | Personal Memory |
| 記憶に登録 | 投稿から本人についての記憶を登録する入口 | 記憶に残す |
| ブックマーク | 後から読む投稿へのしおり。投稿本体の保存とは別 | 保存した投稿、投稿を保存 |
| 保存 | 入力内容やデータを確定する操作 | save |
| 日次サマリー／週間レビュー／日記 | 1日の要約／完了した週の振り返り／本人の記録 | Daily Summary／Weekly Review／Journal |
| 投稿の分析 | 端末内の投稿の集計 | Thought Analytics、思考メモの分析 |
| バックアップ／復元／書き出し | 復旧用の複製／データの復旧／Markdown・JSON等の出力 | Backup／Restore／Export |
| AIレター／AIブログ | 個人向け受信情報／AIのまとまった記事。通常投稿と区別する | AI Letter／AI Blog |

## 文書での書き方

- 初出は「投稿（既存コードの`Thought`）」のように対応を示し、以降の説明は日本語にする。
- 実在する型・パス・API・保存キーはそのまま記載する。名称の統一を理由に保存済みデータを移行しない。
- iCloud／AWSが通常の資料経路。GitHubの説明は旧互換経路と明記する。ナレッジがすべてAWSやGitHubに保存されると一括して説明しない。
- Learnleafの実際のフォルダ名「学習」や資料の原題、AIの固有名は置き換えない。

## 検索時に残す例外

- `Thought`を含む型名・通知キー・SQLiteパス・ログ分類・旧エラーの互換判定は内部名称として保持する。
- AIプロンプト、Mockの応答サンプル、検索用キーワード、既定プロフィール、書き出し形式の既存ヘッダー、配布済み参照資料サンプルは単純置換しない。画面表示の統一と別に互換性を確認する。
- 「週間レビュー」は振り返り機能、「週間サマリー」はそこで作成した要約を指す。
- `MAC_VALIDATION.md`は過去のチェックリスト。現在の検証状態は`CURRENT.md`と`QUALITY_BACKLOG.md`を参照する。
