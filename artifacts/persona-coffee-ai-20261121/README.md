# コーヒー・AI情報担当6人のアイコン

2026-11-21にbuilt-in image_genで6人を個別生成。既存の作品や実在人物に依存しないオリジナル人物。

| 人物 | 役割・雰囲気 | 本番JPEG | 原画像PNG |
| --- | --- | --- | --- |
| しずく | 抽出案内、深緑の髪とターコイズのエプロン | [JPEG](shizuku_coffee.jpg) | [PNG](shizuku_coffee.png) |
| こはく | 文化コラム、栗色の髪・丸眼鏡・ココア色 | [JPEG](kohaku_coffee.jpg) | [PNG](kohaku_coffee.png) |
| あかり | 新モデル速報、銅色のボブとオレンジのジャケット | [JPEG](akari_ai_models.jpg) | [PNG](akari_ai_models.png) |
| りつ | 開発ツール、紺色のショート・イヤホン・ブルー | [JPEG](ritsu_ai_dev.jpg) | [PNG](ritsu_ai_dev.png) |
| せな | 研究案内、アッシュ色のボブ・眼鏡・ラベンダー | [JPEG](sena_ai_research.jpg) | [PNG](sena_ai_research.png) |
| ひな | 活用実験、ゆるいポニーテール・黄と緑 | [JPEG](hina_ai_practice.jpg) | [PNG](hina_ai_practice.png) |

[最終生成プロンプト6件](prompts.json)。PNG原画像と512×512のJPEGを保存。本番JPEGは約51〜68KBで、256KB制限内。画像の編集はせず縮小・形式変換のみ実施。

[本番画像メタデータ](production-icons.json)にUUID・revision2・SHA-256を記録。非公開S3原本のbytesとDynamoDB再取得で照合。icon・revision・updatedAt以外は保持。

本番Webで6人の画像読込・表示を確認済み。iPhoneは既存の設定差分同期を使う構成で、実画面の同期確認は未実施。アプリ・Lambda・Webコードの再配布は行っていない。
