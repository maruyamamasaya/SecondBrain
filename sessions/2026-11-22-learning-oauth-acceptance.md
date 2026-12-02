# 学習Webの本人OAuth受入と記録更新UIの有効化

## 範囲

本人からログイン完了・続行の指示を受けて実施。Git rootと最新CURRENT、前回の本番配布／検証記録を確認しMATCH。実機操作・有料AI生成は保留を維持。並行差分を変更せず、Learnleaf backendファイルも変更しない。

## 本番ブラウザの確認

- 既存の本人ログイン済みタブが別のブラウザ作業に使用されていたため、そのタブを奪わず専用の本番確認タブを作成。既存の正規認証更新で学習APIへ接続できた。token・パスワードを取得・出力しない。
- 同じSecondBrain Webの学習タブでcatalog 425記事を表示。YAML検索で1件に絞り、記事ID `20261005-164731` の実本文を表示。UTF-8／hash検証を通った本文の見出し・段落・リスト・複数行コードを確認。
- `#/learn/records`で読了1件・お気に入り1件・学習時間121分、記事単位の既存記録を確認。
- 戻る操作で本文へ復帰し、「記事一覧へ戻る」で検索語YAMLが維持されることを確認。
- 別の既存プロフィールへ切り替えても学習の425記事・記録集計が同じことを確認し、元のプロフィールへ戻した。本人の学習記録を@プロフィールで切り替えない境界を実画面で受け入れた。
- AIブログ一覧の既存4記事、AIレター一覧、投稿入力dialogの開閉と未送信0文字を確認。レター本文は開かず既読を変えない。投稿送信・AI生成なし。
- 最後の記録再取得で一度「Failed to fetch」となり、「再試行・一覧更新」で正常な記録表示へ復帰。原因は未切分けで、常時通信成功とは記録しない。

## 本番設定の配布

読取受入後、現在の全stateをGit対象外に0600で退避。revision21・291学習区間。S3の最新config.jsを読み取り、他の接続項目を保持してlearning.stateWriteのみtrueへ変更。ETagのIf-Match条件付きでconfig.js 1ファイルだけを更新。enabledはtrueを継続。Cognito・Lambda・DB・記事は変更しない。

CloudFront invalidation `IAVWF78GE4CKN6E0C8JTCQTOL0` はCompleted。CDN設定のenabled=true/stateWrite=trueを確認。`.local/learning-config.json`も同じ値へ更新し、次回配布で読取専用へ戻らないよう保持。公開設定validator成功。

ブラウザで「変更は『記録を保存』で反映します」と、未変更時に無効の保存ボタンを確認。本人の既存記録へ試験PUTは実行していない。配布後のGET stateが退避した全backupとrevisionに一致することを確認した。保存機能の有効化と、本番の実保存成功は区別する。

退避・設定前後・version/hash・記録不変の確認scriptは`CloudBackend/.local/learning-production/`。個人の記録・identity・認証情報はGitや開発文書へ転載しない。

## 現在の状態と継続条件

SecondBrainの同じWeb／ログイン／ヘッダーメニュー内で記事閲覧と本人記録表示が利用可能。記録の更新UIも本番で有効。記録は変更後の「記録を保存」で反映され、未保存の変更は永続化しない。

本番での実保存・競合／応答欠落、iPhoneとの往復、モバイルでの位置精度・時間計測は引き続き未受入。画像・図解・数式等の未対応範囲は学習READMEのとおり。初期の読取確認待ちは解消した。実機操作・有料AI生成なし。Simulator／XCTestDevices作成・削除0、iOS test/buildなし。

復旧が必要な場合は、最新configを取得してstateWrite=falseだけを条件付き反映する。今回の旧config全体や古いstateを無条件に戻さない。
