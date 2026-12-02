# SecondBrain WebのReact表示層

2026-11-22: 共通操作に続き、AI一覧・参照資料・投稿一覧／会話・統計／費用・プロフィール切り替えの表示と、主要画面・編集フォームの初期描画をReactへ移行し、本番へ反映した。認証・保存・再送・改訂競合・URL／履歴のcontrollerと、画像／フォロー等の互換adapterは維持する。旧controllerを撤去した全面的な書き換えではない。

## 構成と所有境界

| 対象 | React表示 | 継続するcontrollerの責務 |
| --- | --- | --- |
| 共通の投稿入口・アカウント・移動検索 | `browser-ui.jsx` | 既存nodeの移動、投稿／profileへの委譲 |
| AIカード | `views.jsx`のPersonas／Avatar | 取得、フィルター、画像の認証とSHA検証、フォロー保存、編集開始 |
| 参照資料 | Documents／DocumentCard | 検索model、階層、開閉記録、参照設定／削除の確認と保存 |
| 公開情報 | PublicFeeds | 取得、許可host検証、更新／停止の保存 |
| 投稿一覧・会話・プロフィールの投稿 | Post／rows | 混合ページ取得、カーソル、同一ID再送、返信polling、localStorage、プロフィール分離 |
| タグ・AI発見・フォロー一覧 | chips／People | 検索条件、プロフィール遷移、フォローの実処理 |
| 統計・費用 | Summary／table | 全件集計、期間／人物選択、料金未計算と概算の判定 |
| プロフィール切り替え・資料選択・復元差分 | profileChoices／sources／restore | セッション世代、改訂、処理中ロック、明示保存 |
| 主要画面・編集フォーム | ビルド時のHTML契約→TemplateNode | 非制御inputの値・disabled・未保存下書き・保存／離脱処理 |
| AIブログ・AIレター | 既存`reading.jsx` | 既存認証・画像／本文取得・既読・router |
| 学習 | 既存`../web-learning/learning.jsx` | 既存Learnleaf client、CAS保存、学習記録・router |

Web配信はS3＋CloudFront、認証・保存・AI生成は既存Cognito／API Gateway／Lambda等を使う。React／React DOM／esbuildは既存のpackage.json／lockfileを再利用し、依存追加・外部CDN・Next.jsサーバーは導入していない。

## フォームの互換性

`generate-form-contract.cjs`は配布対象の`index.html`から静的なタグ・属性・文言・初期値をビルド時に読み、`build-views.cjs`の仮想moduleとしてbundleへ含める。実行時に利用者のHTML文字列を挿入する方式ではない。DOM ID、SVG参照、ラベル、defaultValue／defaultCheckedを保持し、起動時にReactで主要画面とフォームを初期化する。その後、この静的rootは再描画せず、入力・選択肢・disabled・改訂等は既存controllerへ委譲する。起動前のブラウザ復元値も保持する。

これにより表示移行とフォームの状態管理変更を同時に広げない。将来フォームをReact stateへ移す場合は、既存controllerの直接操作を対象ごとに撤去し、保存失敗・処理中ロック・改訂競合・離脱・下書き復元を再検証する。

動的一覧は専用rootへ渡し、controllerが内容を消す前にclearでunmountする。認証終了ではresetを呼ぶ。投稿行は投稿由来＋IDをkeyとし、追加取得で既存行と展開状態を保持する。画像・フォロー等のNativeRegionはDOM変更の範囲を限定し、非同期結果と副作用は既存controllerの世代・接続状態の検証を維持する。読み込み・空・失敗・再試行の文言と導線も引き継ぐ。

controller内の従来描画は互換fallbackとして残る。通常配信ではviews.jsをapp.jsより先に読み、React経路を使う。fallbackの存在を理由に新しい画面を旧方式で増設しない。静的フォームrootの再描画、既存controllerが所有する入力欄の不用意な再マウントは避ける。

## ビルド

Node 20以上を使用する。既存node_modulesがあれば再インストール不要。初回だけこのディレクトリで`npm ci`する。

```sh
PATH=/opt/homebrew/bin:$PATH npm run build:views
PATH=/opt/homebrew/bin:$PATH npm run build:browser
```

生成先は`../admin/views.js`と`../admin/browser-ui.js`。生成物を直接編集しない。`npm run build:all`はreading／learning／browser／viewsを生成する。主要画面とフォームの既存HTML契約を変更した場合もviewsを再ビルドする。

本番版とローカルに別作業の差分がある場合は、最新本番HTMLと今回のcontroller差分を候補フォルダへ構成し、そこからビルドする。

```sh
PATH=/opt/homebrew/bin:$PATH node build-views.cjs --admin-dir /absolute/path/to/candidate
```

候補のindex.htmlを契約として同じフォルダのviews.jsを生成する。公開config・秘密情報・API・DB・別機能をまとめて配布しない。

## 検証

Git rootから実行する。

```sh
/opt/homebrew/bin/node --test --test-force-exit CloudBackend/tests/test_admin*.cjs CloudBackend/web-reading/*.test.cjs CloudBackend/web-learning/learning.test.cjs
```

2026-11-22の最終回帰194件成功。`views.test.cjs`は実HTML・実controller・配布bundleを組み合わせ、全ID／非制御フォーム、入力保持、カードの操作分離、資料階層と開閉、選択checkbox、投稿keyと本文展開、ログアウト、コピー失敗、安全な文字列表示、費用の未計算・空テーブル、復元差分を検証する。本番候補だけの確認は`SECONDBRAIN_ADMIN_DIR=/absolute/path/to/candidate`を指定し、同テスト8件が成功した。

`node CloudBackend/web-reading/preview-migration.cjs [候補フォルダ]`は127.0.0.1:8775で実HTML／CSS／controllerと架空データの画面を配信する。認証とfetchを代替し、変更系requestを拒否する。CSPでも外部通信とフォーム送信を禁止する。確認用サーバー・テスト・ソースはadmin配布物へ含めない。

ローカルでは移行前後のAIカードの表示文字列と幅・高さ一致、390CSS pxで横はみ出し0、資料検索と投稿下書き保持を確認。本番ではAI68人、資料83件、学習425記事、ブログ4件／レター1件、プロフィール往復・編集下書き保持・統計、1440／390CSS pxの横はみ出し0・ブラウザerrorログ0を確認。実保存・フォロー変更・有料生成・本番ログアウトは今回実行していない。

## 配布・復旧

本番対象はviews.js／browser-ui.js／workspace-modes.js／app.js／workspace.js／user-profiles.js／index.html。最新本番を退避し、全既存対象のETagを照合してから各PUTにもIf-Match、新規bundleにはIf-None-Matchを指定する。bundleと互換controllerを先に、HTMLを最後に配布する。CloudFront invalidation完了後、公開7ファイルのSHAを照合する。

2026-11-22は並行更新を検出して書き込み前に再取得し、編集／下書き保持の変更を維持して反映した。退避・候補・公開manifest・確認画像は`../.local/react-migration-release/`。復旧も最新ETagを照合して対象ファイルだけを戻す。S3＋CloudFront、API、認証、DB、CSS、公開configの構成変更は行っていない。

## 画像キャッシュ

`SecondBrainPersonaCache.image`を投稿一覧／詳細・ブログとAIアイコンで共用する。API接続先・ログイン利用者別に、投稿ID・画像番号（アイコンは人物ID）・SHA-256をキーとしてCache Storageへ保存する。再読込時もSHA-256を検証し、破損時は通常取得。同時取得は共通化し、7日、128件または48MiBを超えた古い利用順から除外する。68人のアイコンは元JPEG合計約3.1MBで、従来のlocalStorage100万文字上限だけでは全員分を保持できなかった。

Cache Storageが使えない場合、投稿画像はlocalStorageのJSON300万文字上限へfallbackする。AIアイコンの従来localStorage100万文字キャッシュは即時表示用に維持する。上限超過・保存拒否は表示を妨げず通常取得する。ログアウト時は両領域を消去し、古いセッションの遅延結果は保存しない。外部記事画像は配信元のHTTP設定に従う。

`deploy.py`は`static_assets.py`で同梱静的画像のSHA-256を計算し、`static-images/<内容SHA-256>/<ファイル名>`へ展開する。`static-assets.js`の対応表とHTML／CSS／JS中の画像参照を自動生成し、動的なヘッダー画像とプロフィールの選択画像も対応表を使う。画像の変更時だけURLが変わり、変更しなければ同じURLを使う。内容SHA付き画像は`public, max-age=31536000, immutable`、対応表・HTML／JSは`no-store`。画像を先に配置し、HTMLを最後に切り替える。既存URLを削除せず、開いたままの旧画面や復旧時の参照も保持する。

配布候補だけを生成する場合は、Git rootから`python3 CloudBackend/scripts/static_assets.py --source CloudBackend/admin --destination CloudBackend/.local/web-assets`を実行する。元の画像ファイル名・テンプレートIDは手作業で変更しない。限定配布でも同じ処理を通し、画像本体・対応表・参照元を一緒に配置する。画像だけを従来の固定URLへアップロードする操作では自動切替は行われない。配布後の再読み込み・画面表示で新URLを取得する仕組みであり、開いた画面をpushで更新する機能ではない。

2026-11-23に本番キャッシュscriptと接続を反映し、静的画像21件のHTTP設定も更新。公開26件のSHAとCache-Controlを照合、CloudFront Completed。本番Chromeでブログ5枚の再読込後画像API0件・アイコンAPI0件、SVGの2回目転送0Bを確認。退避・候補・照合記録は`../.local/image-cache-release/`。
