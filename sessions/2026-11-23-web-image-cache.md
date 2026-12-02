# Webアイコン・画像のブラウザキャッシュ

- 要求はSecondBrain Webの配信・画像取得に一致（MATCH）。Git root・CURRENT・用語・CODEMAP・TESTING・OPERATIONS・Web READMEと実装を確認。
- 既存AIアイコンは利用者別・SHA付きの7日／100万文字キャッシュがある。一方、投稿一覧・投稿詳細・ブログの画像は再表示時にAPI取得していた。
- `persona-cache.js`へ認証付き画像の共通キャッシュを追加。接続先／ログイン利用者／投稿ID／画像番号／SHAで分離し、同時取得共通化、再読込後の再利用、SHA照合、破損時再取得、最終利用7日・JSON300万文字上限、ログアウト時消去・遅延保存防止。保存拒否・上限超過時も通常表示する。
- 投稿一覧・詳細・ブログから共用し、reading.jsを再ビルド。外部記事画像は配信元のHTTP設定に従う。AIアイコンの既存設定は維持。
- 通常配布scriptの静的画像を`public, max-age=86400`へ変更。HTML／JS／configはno-storeを維持。固定URL差替えは最大1日旧表示となり得るので、即時反映時は別URLを使う。
- 対象Nodeテスト42件と読書6件成功、reading build成功、配信設定6パターン成功、対象diffの空白チェック成功。全Web回帰196件成功。
- 本番配布・AWS変更は未実施。既存の広範な未コミット作業を保持。Simulator／XCTestDevicesの作成・削除はなし（iOS検証対象外、容量計測なし）。
