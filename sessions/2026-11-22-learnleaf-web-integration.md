# LearnleafのWeb統合・SecondBrain側

## 判定と境界

ユーザーが両リポジトリを明示したためLearnleafを読取調査。双方のGit root・AGENTS/CURRENT、Learnleafのhandoff・計画・OpenAPI・fixture・app.py/common認証実装・CloudRecordMerge/StudyRecordMerge、SecondBrainの認証／navigation／ブログ／レター／service認証／IaCを確認。Project ContextはMATCH。両方に多数の既存差分があり、リセット・一括上書き・commit・pushを行っていない。Learnleafファイルは変更していない。契約変更も不要だった。

## 変更ファイル

- `CloudBackend/web-learning/`：独立React画面、v2 client、Swift互換merge、公開設定検証と例、架空fixtureの写しと隔離preview、単体／React操作テスト、接続引継ぎREADME。
- `CloudBackend/admin/learning.js`：生成した静的bundle。
- `CloudBackend/admin/index.html`・`style.css`：学習入口／root・bundle読込・本文補助スタイル。
- `CloudBackend/admin/auth.js`：401で拒否されたaccess tokenだけを期限切れ扱いにし、既存の更新集約を再利用。
- `CloudBackend/admin/app.js`：設定による要求scope追加、学習のログアウト／初期化／離脱保護・画面名。
- `CloudBackend/admin/workspace-modes.js`：学習一覧・記事URL・履歴／位置の接続。
- `CloudBackend/admin/config.js`：設定文書への案内のみ。実接続値は未設定。
- `CloudBackend/infra/template.py`：既定falseのLearningScopesReady、Web clientだけの条件付き学習scope、本文originのCSP parameter。
- `CloudBackend/scripts/deploy.py`：任意の`--learning-config`と前回設定の保持・検証。
- `CloudBackend/web-reading/package.json`：既存依存を使う独立学習bundleのbuild command。依存更新なし。
- `CloudBackend/tests/test_admin_auth.cjs`・`test_admin_workspace_modes.cjs`・`test_learning_config.py`：認証競合・学習URL／履歴・scope／設定の回帰。
- `CURRENT.md`・`ARCHITECTURE.md`・`CODEMAP.md`・`TESTING.md`・`OPERATIONS.md`：現状・入口の追記。

並行作業が継続中であり、これらの共有ファイル全体をこのタスクだけの変更とは扱わない。

## 動作

学習画面は既定無効。本番未配布。本人の記録は@プロフィールから独立。記事IDを維持し、SecondBrainのDOCUMENTSへ複製しない。GET meの契約版・権限を確認後にcatalogを取得。署名本文は許可origin／UTF-8／CRLF正規化SHA256を照合。HTMLは文字列化し、危険リンクはリンク化しない。外部AI／ペルソナへ記事を送らない。

記録はrevision CAS。削除された記事の記録も保持する。Swift Dateの基準、読了／お気に入り解除、コレクション削除・所属、UUID衝突、読書位置日時を移植。PUT成功はrevisionだけが返る実装に対応。応答欠落・409はGETで再確認して統合し、PUTを自動再送しない。未保存の離脱と保存中移動を保護。可視・フォーカス中の時間だけを区間化し、明示保存する。読書位置の保存も明示操作。

## 検証

- 着手時の既存認証・navigation・プロフィール／未保存・ブログ／レターの対象テスト成功。標準nodeは古いため`/opt/homebrew/bin/node`を使用。
- 最終Web回帰：123件成功（既存Web＋学習8件＋認証／学習履歴追加を含む）。jsdomで架空本文・安全性・記録UI／revision・遅延結果破棄を確認。
- Python設定／IaC境界：2件成功。Web clientのscope初期無効とAppClient/NotesClient保持、公開設定の拒否条件。
- 学習bundle build成功。deploy scriptの構文確認と`git diff --check`成功。
- 実ブラウザ・AWS実接続・本番CSP・実425件本文・同時端末往復は未確認。追加実機操作・有料AI・AWS配布なし。Simulator／XCTestDevicesの作成・削除は各0（XCTestDevices容量は未調査、iOSテストなし）。

## 接続引継ぎ・残課題

`CloudBackend/web-learning/README.md`に接続先設定、必要client/scope、ローカル控えの正確なWeb origin、配布順・復旧手順を記載。ローカル控えはAWS現行確認の代わりにならない。共通scope→v2／CORS→本人identityリンク→SecondBrain client／CSP／Web配布→再認証→読取受入→退避後に書込解放の順。

Markdownの簡易表示、相対Wiki Link・節リンク・画像／図解・コレクション改名UI、位置の精度・学習時間の実ブラウザ挙動・複数タブ／iPhone同時更新の受入が残る。Web AI／音声／Office／記事編集／複数ログインは対象外。旧APIと保存領域は維持。復旧は新入口／書込を無効にし、旧stateの無条件上書きはしない。
