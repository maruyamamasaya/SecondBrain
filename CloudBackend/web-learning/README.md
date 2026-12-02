# SecondBrain Webの学習

2026-11-22: 本人OAuthの425記事一覧・本文・学習記録を受入。全backup退避後にstateWrite=trueとし、読了／お気に入りの有効・解除、読書位置、コレクションの作成／所属解除／削除を本番で明示保存した。iPhoneアプリ2本とLearnleafの保存領域を維持する。製品全体の役割は今回固定しない。

契約の正本はLearnleafの`design/secondbrain-web-integration-plan.md`、`backend/aws/contracts/integration-v1.openapi.json`、`backend/aws/INTEGRATION.md`。対応版は`learnleaf.integration.v1`。同梱の`integration-v1.fixture.json`は2026-11-22時点の架空fixtureの写しで、元のダミーhashを保持する。Learnleafのbackendは変更していない。

## 画面と保存

`#/learn/records`で本人の学習記録と原本にない記事の過去記録を確認する。`#/learn`で記事のタイトル・パス・タグを検索し、`#/learn/articles/{articleId}`で本文を読む。共通メニュー・既存ログイン・履歴を使う。読込中、空、未検出、失敗と再試行を表示する。記事更新409では一覧を再取得する。本文は署名URLの許可origin、UTF-8、CRLF→LFのSHA256を検証する。HTMLはReactの文字列として表示し、画像・埋込を取得しない。見出し・段落・強調・コード・リスト・引用・表を表示する。HTTPSリンクのみ有効化し、Wiki Linkはcatalogの一意なID・タイトル・パス・aliasから解決する。相対パスと節への移動、重複見出しIDも扱う。曖昧なタイトルから記事を推定しない。

記録はGETで取得した全backupとrevisionを保持する。読了・お気に入り・コレクション所属／作成／改名／削除、スクロール後500msの位置記録と手動の「現在の読書位置を記録」、フォーカスのある可視タブでの30秒区間の時間記録に対応。記録は明示保存でPUTする。記事一覧から消えた記事の過去記録も保持する。Dateは2001年基準の秒数。プロフィールUUIDをAPIへ送らない。読書位置は本文内の相対位置で同じhashのとき復元する。

SwiftのCloudRecordMergeとStudyRecordMergeから、読了の3者選択、お気に入りの解除、コレクション削除／所属差分、学習区間UUIDの衝突拒否、最新日時の位置を移植した。PUTの応答はrevisionのみなので送信backupを成功時のbaseとする。409／応答欠落はGETして統合し、反映済みなら成功に確定する。未反映の変更が残る場合だけ次のPUTを明示操作で行う。未保存・保存中の移動を保護する。永続オフライン保存はなく、ログアウトはメモリと遅延結果を破棄する。

## ローカル検証

既存`CloudBackend/web-reading/node_modules`を再利用し、依存の追加・更新は行わない。

```sh
cd CloudBackend/web-reading
PATH=/opt/homebrew/bin:$PATH npm run build:learning
cd ../..
/opt/homebrew/bin/node --test CloudBackend/tests/test_admin*.cjs CloudBackend/web-reading/reading.test.cjs CloudBackend/web-learning/learning.test.cjs
python3 -m http.server 8765 --bind 127.0.0.1 --directory CloudBackend
```

ローカルプレビューは`http://127.0.0.1:8765/web-learning/fixture.html`。架空fixtureから検証用本文と実hashを作り、APIをメモリで代替する。本番token・記事・AWSには接続しない。画面を再読込するとfixtureに戻る。`fixture.*`をadmin配信へコピーしない。プレビューは実認証成功の証拠ではない。

## 本番接続の設定と順序

`config.example.json`を別の公開設定JSONへコピーし、実際のAPI URLとS3の正確なoriginへ置き換える。秘密鍵、旧sub、owner、S3 keyを入れない。`enabled:false`・`stateWrite:false`が初期値。通常の`CloudBackend/scripts/deploy.py`に`--learning-config /absolute/path/config.json`を追加すると設定を検証し、配布用`config.js`の`learning`へ反映する。配布成功後は`.local/learning-config.json`を保存し、引数省略時も継続する。設定を失った別Macから配布しない。

1. AWS上の現行設定を読取照合・退避する。このタスクではAWS照合をしていない。ローカル`.local/outputs.json`の控えではWeb originは`https://d21p2t01zzan3k.cloudfront.net`、Web clientは`74o392pocvogbadm2t167iju4l`。callback/logoutは同originの`/index.html`。
2. Learnleaf側が共通Cognito resource serverの3 scope、v2 authorizer/API、APIとS3の正確なoriginのCORSを配布し、本人identityリンクをプレビュー・退避後に作成する。旧APIは維持する。
3. SecondBrain既存Web clientのscopeを追加する。IaCの`LearningScopesReady`は既定`false`。`--learning-config`の`enabled:true`を明示した場合だけこのparameterを`true`へ変更するため、scope作成を先に完了する。AppClient／NotesClientへは追加しない。要求scopeは既存openid/email/adminに`learnleaf/article-read`、`learnleaf/state-read`、`learnleaf/state-write`を加える。adminだけでは学習APIは使えない。
4. CSPの`LearningContentOrigin`へS3のoriginを設定する。APIは既存の同リージョンexecute-api許可を使う。独自APIドメインを使う場合はCSPを別途追加する。認証・scope・CSPと静的bundle/configを組で配布する。refresh tokenだけでscopeが増えるとは扱わず、学習画面の再認証からPKCEログインをやり直す。
5. 最初は`stateWrite:false`で読取受入。425件のID/hash・旧記録不変・実ログイン・プロフィール切替・投稿・ブログ／レター・履歴・未保存編集を確認する。記録を退避した後に`stateWrite:true`としてiPhoneとの往復を別途受け入れる。

復旧は`enabled:false`・`stateWrite:false`へ戻して入口の通信を停止し、必要なら退避済みWeb成果物へ戻す。Cognitoの追加scopeを残しても新機能は動かない。旧API・記事・DBは削除しない。配布後の更新を失うため旧stateを無条件復元しない。

## 未確認・制限

- AWS新認証・identityリンク・scope/CSPは配布済み。本人OAuthで425記事・hash照合済み実本文・既存記録の表示とプロフィール切替による所有者不変を確認。現在はenabled=true/stateWrite=true。本番での実保存・競合受入、iPhoneとの往復は未実施。詳細は`sessions/2026-11-22-learning-oauth-acceptance.md`。
- jsdomで操作・安全性・記録更新を検証。Chromeのローカルfixtureで本文表示・読了変更・CAS保存・離脱保護・一覧への反映を確認。実ブラウザのモバイル表示、スクロール精度、フォーカス／学習時間、複数タブ／iPhoneとの同時更新は未受入。
- Markdownの一般的な文章・表・リスト・コード・リンクを表示。数式・私有画像・図解・複雑な入れ子やMarkdown全仕様は未対応。HTMLを実行しない。全425記事の実本文表示は未確認。
- 原本の未知フィールドは通常のコピーで保持するが、将来schemaの互換性は未保証。
- メモリの未保存記録は再読込・破棄で失われる。自動PUT・バックグラウンド送信・旧Docsify記録取込はない。
- 学習AI・有料POST・音声・Office・記事編集・外部AI／ペルソナ参照への自動拡張は追加しない。

## 取得の混雑対策

学習APIの通信開始を650ms以上離し、navigator.locksが使えるブラウザではタブ間で待機時刻と429を共有する。認証確認は開始枠を確保する前に行い、refresh完了後の同時開始を避ける。GETと読取専用の署名URL発行だけ、一時失敗を最大2回再取得する。記録PUT・有料処理を自動再送しない。署名本文のGETにはtokenを送らず、失敗段階だけを診断する。失敗時は本文読込中表示を終了し、手動再試行を案内する。運用bootstrapの遅い完了が学習の未保存変更を再初期化しない。

本番の受入・保持比較・復旧方法の正確な範囲は`../../sessions/2026-11-22-learning-web-production.md`を参照。iPhoneとの実往復と有料AIは引き続き未実施。
