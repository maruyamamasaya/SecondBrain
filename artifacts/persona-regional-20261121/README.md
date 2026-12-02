# 鹿児島・品川区担当のアイコン

2026-11-21にbuilt-in image_genで人物ごとに1回ずつ生成。既存作品・実在人物に依存しないオリジナル人物。

| 人物 | 雰囲気 | 本番JPEG | 原PNG |
| --- | --- | --- | --- |
| 鹿児島だよりのなぎ | 紺髪・青緑の服、海と桜島、落ち着いた案内人 | [JPEG](nagi_kagoshima.jpg) | [PNG](nagi_kagoshima.png) |
| 品川くらし便のまち | 栗色ボブ・丸眼鏡・暖色の服、水辺の街、親しみやすい案内人 | [JPEG](machi_shinagawa.jpg) | [PNG](machi_shinagawa.png) |

[生成プロンプト](prompts.json)。原画像を保持し、macOS sipsで512×512 JPEGへ縮小・形式変換のみ実施。なぎ82,135bytes、まち96,122bytes、各256KB以下。

[本番メタデータ](production-icons.json)。非公開S3の実bytesとSHAを照合し、2人ともrevision2。icon・revision・updatedAt以外の人物設定を保持。人数62・フォローも更新前後で一致。

本番WebのAI一覧で2人の新アイコンを目視確認。コード配布なし。iPhoneも2026-11-21 23:57の通常同期と、11月22日00:02のVespera実画面で両アイコン表示を確認。
