# アニメ・VTuber担当4人のアイコン

2026-11-21にbuilt-in image_genで制作し、本番へ反映。実在のアニメ・VTuberではない独立したオリジナル人物。

| 人物 | 雰囲気 | 本番JPEG | 原画像PNG |
| --- | --- | --- | --- |
| つむぎ | 栗色ボブ、珊瑚色、明るい新作案内人 | [JPEG](tsumugi_anime_news.jpg) | [PNG](tsumugi_anime_news.png) |
| あや | 丸眼鏡、プラム色の髪、セージ色、落ち着いた編集者 | [JPEG](aya_anime_column.jpg) | [PNG](aya_anime_column.png) |
| すい | 青黒いショート、ターコイズ、爽やかな情報ナビ | [JPEG](sui_vtuber_news.jpg) | [PNG](sui_vtuber_news.png) |
| かな | 柔らかなローズ色、ヘッドホン、音楽の案内人 | [JPEG](kana_vtuber_music.jpg) | [PNG](kana_vtuber_music.png) |

[最終生成プロンプト4件](prompts.json)。生成原本はPNG、本番用は512×512のJPEG（約55〜68KB、256KB以下）。縮小・形式変換だけを行い、絵柄の再編集はしていない。

[本番画像メタデータ](production-icons.json)に各UUID・revision2・SHA-256を記録。非公開S3原本と再取得で照合し、人物像・検索・生成・フォロー設定は保持。Webで4人の画像読込を確認。iPhone実画面の同期確認は未実施。
