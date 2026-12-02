# ニュース画像のURL参照（AWS／Web配布済み）

- MATCH。既存作業を保持し、ニュース投稿の画像はURL参照のみとする。記事画像がない場合・取得失敗時は本文のみ。代替生成・画像S3保存を行わない。
- `news_images.py`: RSS画像、og:image/Twitter画像を抽出。記事HTML取得は既存公式配信host・明示設定domain限定、HTTPS・転送禁止・600KB・3秒。画像本体をサーバーで取得しない。
- Workerはニュース担当／外部出典付き投稿でmedia.prepareを呼ばずsource_only。media自体もニュース担当では設定ON／ブログheader指定にかかわらず予算／OpenAI／S3へ進まない。ニュース担当は生成ヘッダ必須ブログの担当から除外。
- iPhoneは記事参照を添付済み画像より優先、失敗画像の枠を出さない。一時メモリ読み込みだけで写真DBへ保存しない。端末ニュース生成には任意画像解決closureを追加し、出典snapshotを保存。既存の代替画像生成関数を削除。
- Webは参照画像を優先し、画像エラーで枠を取り除く。ニュース画像なしでもS3画像へfallbackしない。外部HTTPS画像用CSPを準備。
- 同時進行の地域ニュースチャットから連絡を受け、read_threadでユーザーの「連携して本番反映まで進めて」を確認。地域9配信・2人・64人上限と統合し、こちらがAPI/Worker/Web配布を担当。地域担当の本番登録は別チャットが担当。
- 指定Simulator向けbuild成功、Core14件成功。ニュース専用backend6件成功、Web画像2ケースを含むworkspace13件成功。全backendは地域境界・RSS衝突の修正後再実行中。
- 本番はまだ未変更。地域release基盤に画像差分だけ統合し、別作業のAI診断変更を混入させない方針。
- Simulator起動・XCTest実行なし。テスト端末作成0・削除0、XCTestDevices 12KB（空のrootのみ）。Core試験はMac上。


## 最終検証・配布

- local backend全206件、Web全51件、Core15件成功。画像URL・本文だけの端末ニュース保存を追加確認。最初のRSS衝突／地域境界の失敗は調整後の全体試験で解消。
- 本番退避時に別作業の診断修正を検出。古い地域ZIPによる上書きを中止し、最新本番API/Workerを再取得してその修正を保持。地域側の64人・37配信・地域絞込／同一URLvalidator共有と画像差分だけを統合。
- 実配布候補Worker44件・API117件成功、JS構文・cfn-lint成功。候補ZIPは`CloudBackend/.local/news-image-release`、本番退避は`news-image-before`。
- CloudFormation Change SetはCode2件・SecurityHeadersとそれに依存する既存ARN参照のみ。全リソース置換なし、設定・認証・予算のパラメータ保持。UPDATE_COMPLETE。
- API SHA: `0d24cd7078de355d7988e12d374424e0f78a9b86fbbd61de89a42562eb5ae201`
- Worker SHA: `4292b8bd07ab11df16e6891adad1ec8f4ce23ea9db610d8a8fa3af74000d2a35`
- Webは最新本番の`workspace.js`のmedia関数、`app.js`のopenPostだけを更新し、並行作業のナビ・診断・ページング変更を上書きしない。S3再取得一致、CloudFront invalidation `I8FMGK3URUIC10IF6EPDUTLGL6`、公開HTTP応答のHTTPS画像CSP反映確認。
- 地域担当チャットへ配布完了を連絡。地域人物2人の登録・feed取得確認はそのチャットが継続する。
- 有料生成を検証のために起動していない。新しい実ニュース投稿の本番生成・実画像のWeb／iPhone目視は未確認。iPhoneの実機導入は未実施。
- commit/pushなし。既存投稿・画像の削除、一括書換えなし。

## 最終の判定補強と本番確認

- 名前に「ニュース」を含まない気象・行政担当も、`publicFeedSourceIds`が設定されていればニュース担当として扱う。画像生成設定ON／ブログheaderでも無生成・無S3の専用テストに追加。`news_images.py`だけを後続配布しUPDATE_COMPLETE。
- 最終API SHA: `ad50b755ce3b3c6f727e38e9a7d0a21d8d5117984189c5e7700689aac2813ae4`
- 最終Worker SHA: `86e4688bb96380887586c5b877c4f0f3c913ec1f83a3defdd027e3215cf7fef5`
- 最終Worker候補44件成功。Web2ファイル・CSPも再照合一致。最終SwiftUIコードの指定Simulator向けbuildも成功。
- 本番Webの認証済み画面でAI62人、品川くらし便のまち／鹿児島だよりのなぎの表示を確認。「公開情報の共有取得」の更新を1回実行して「反映しました／登録37件／新しい情報あり35件」を確認。生成や投稿を手動実行していない。
- 地域担当チャット側でも地域9配信の状態ok・60見出し・2人の設定と各2件の参照選択を確認済み。
- XCTestDevicesは最終12KB。テスト端末作成0・削除0。iPhone実機への導入・実画像の実画面確認は未実施。
