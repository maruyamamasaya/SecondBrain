# 鹿児島・品川区担当のアイコン制作・本番反映

- 要求はSecondBrainのAI人物画像追加でMATCH。Git root・CURRENT・imagegenスキル・既存画像登録手順を確認。既存の未コミット変更を保持。
- built-in image_genを1人1回、2回使用。なぎは青緑・落ち着いた海と山、まちは暖色・丸眼鏡・親しみやすい街の案内人。原PNGと512px JPEG、最終プロンプトを`artifacts/persona-regional-20261121/`へ保存し、両方目視確認。
- Python画像ライブラリが現環境にないため追加インストールせずmacOS標準sipsで縮小・JPEG形式変換。82,135／96,122bytes、各256KB以下。生成原画の内容編集なし。
- 本番接続先・所有アカウント・人物UUID／名前／revision1を照合。旧人物データをgitignore対象`.local/regional-icons-before-put.json`へ退避。
- 非公開S3へhash付きキー・暗号化で保存しbytes一致を検証。旧revision条件付きのPut型transactionで2人を一括更新。revision2、画像metadata・S3 bytes一致を再取得確認。
- icon／revision／updatedAt以外の全人物項目、人数カウンター、フォロー項目が前後一致。検索範囲・役割・画像生成設定などを保持。
- 本番確認専用Chromeタブで「気象」を検索し、品川・鹿児島の両カードに新アイコンが表示されることをスクリーンショットで目視確認。ブラウザ接続が未接続だったためnative Chrome操作を利用。既存の利用中タブは変更しない。
- アイコンは人物データ更新のみで反映。アプリ／Lambda／Webのコード・schema・依存変更なし。既存テスト・Xcode buildは繰り返さず、画像形式・サイズ・実保存・実表示を検証。iPhone実機同期は未確認。
- Simulator／XCTest使用なし。テスト端末作成0・削除0、DerivedDataや端末データの削除なし。commit/pushなし。
