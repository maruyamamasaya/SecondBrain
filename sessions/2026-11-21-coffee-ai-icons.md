# コーヒー・AI情報担当6人のアイコン

- 要求はMATCH。Git root、CURRENT、imagegenスキル、既存人物定義・S3画像metadata・直前の4人の画像更新手順を確認。既存の未コミット変更を保持。
- built-in image_genを人物ごとに1回、合計6回使用。しずくは穏やかな抽出案内人、こはくは眼鏡の文化コラム編集者、あかりは銅色ボブのニュース担当、りつは紺髪の開発者、せなは眼鏡とアッシュ髪の研究案内人、ひなは黄・緑の活用実験係。全6枚を目視確認し、独立したオリジナル人物として制作。
- artifacts/persona-coffee-ai-20261121に6枚の原PNG、512px JPEG、最終プロンプト、本番画像metadataを保存。JPEG bytesはしずく50,946、こはく68,095、あかり57,188、りつ54,097、せな58,825、ひな65,695。すべて256KB以下。生成画像は縮小・形式変換だけを行い、元画像を保持。
- 本番接続先・アカウント・各UUID／名前／revision1を読み取り照合。既存設定はgitignore対象.local/coffee-ai-icons-before-put.jsonへ退避。非公開S3へ内容hash付き・暗号化で保存し、実bytes一致を確認。
- 6人の全項目を保持するPut型transactionを使い、旧revisionを条件に画像参照・revision・updatedAtだけを一括更新。6人ともrevision2。再取得した全項目からicon・revision・updatedAtだけを除き、更新前と完全一致を検証。旧S3画像や他のAIを削除・変更せず、フォロー・検索・人物像・通常投稿画像設定・週次Scheduler・人数60は維持。
- UUIDとプロンプト／JPEGの対応、JPEG形式・512px・bytes・SHA・revisionを全6件で再照合。コード・保存schemaの変更がないため既検証の回帰テストやXcode buildを繰り返さず、画像と実保存・実表示を検証した。git diff --check成功。
- 本番Webは既存の利用中タブを保持し、確認専用タブで管理AI一覧を開く。珈琲検索で2人、個別名検索でAI4人の画像読込を確認。遅延読込で最初は未取得だった画像も、対象カード表示後に確認。せなの最後の1件もスクリーンショットで目視確認。
- アイコンは人物データ更新で反映できるためアプリ／Lambda／Webコードの再配布なし。iPhoneは既存の改訂／SHA差分同期の対象だが、今回の実機同期・表示は未確認。
- Simulator／XCTest使用なし。テスト端末作成0・削除0、XCTestDevices残量12KB。DerivedData・端末データの削除なし。
