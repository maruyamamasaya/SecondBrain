# Learnleaf Webの読書・記録操作を補完

2026-11-22。ユーザーの「実装までお願い」を受け、前回のローカル実装に残った読書・記録操作を実装。Git root・最新CURRENT/AGENTS・学習コード・テストとnavigation、LearnleafのArticleLinksを再確認。MATCH。既存の並行差分を保護し、Learnleafファイルは変更していない。

## 変更

- `CloudBackend/web-learning/markdown.jsx`を追加。Reactの安全な要素だけを生成し、表・リスト・引用・強調・インライン／複数行コード・水平線・frontmatter除外を表示する。HTML・画像取得・危険リンクは有効化しない。
- `article-links.mjs`を追加。catalogから相対パスと一意な記事名を解決し、曖昧な同名記事を選ばない。節リンク・重複見出しIDと位置割合を扱う。
- `learning.jsx`でコレクション改名とスクロール後500msの読書位置記録、記事内／記事間の節移動を接続。PUTは明示保存のまま。
- `merge.mjs`でPUT応答欠落後のGETが統合済み記録と一致する場合は成功に確定し、再PUTを求めない。未反映の差分は保持して次の明示操作を待つ。
- `learning.test.cjs`に本文表示／相対リンク／位置記録／CAS競合テストを追加。`admin/learning.js`を再生成し、`admin/style.css`に表・引用・節位置の表示を追加。
- README/CURRENT/CODEMAP/TESTINGを更新。前回sessionはその時点の記録として保持。

## 検証

- `/opt/homebrew/bin/node --test CloudBackend/tests/test_admin*.cjs CloudBackend/web-reading/reading.test.cjs CloudBackend/web-learning/learning.test.cjs`：131件成功。うち学習12件。
- `python3 -m unittest discover -s CloudBackend/tests -p test_learning_config.py -v`：2件成功。
- 独立学習bundleのbuild成功、`git diff --check`成功。
- 127.0.0.1限定の一時HTTPサーバーとChromeで架空fixtureを操作。記事一覧→本文、HTMLと危険リンクの文字表示、読了変更→CAS保存→未送信表示解消、離脱保護、一覧へ戻って保存済み読了が表示されることを確認した。ブラウザのJS confirm操作で一時停止し、ネイティブの確認ダイアログから復帰した。本番認証／記事は使っていない。

## 継続する境界

学習は本番無効・未配布。AWS新認証・本人identityリンク・CORS/S3/CSPの実接続、425記事の実表示、モバイル表示と位置精度、複数端末の記録往復は未受入。数式・私有画像／図解・複雑な入れ子のMarkdown表示は別途。iPhoneアプリ2本・製品役割を固定しない方針を維持。外部AIへの記事転送、有料生成、実機操作なし。Simulator／XCTestDevicesの作成・削除は0、iOSテストなし。
