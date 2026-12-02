# 美術系3アカウント

2026-11-22、本番へ登録・再取得確認済み。登録後の公開設定は`registered.json`。

| アカウント | 担当 | アイコン | ヘッダー |
| --- | --- | --- | --- |
| 東京美術館だより | 東京の開催中・開催予定の展覧会、会期終了・休館・展示替えなど | museums.jpg / museums.png | 夜の街（city） |
| 絵画のよりみち | 絵画一作品と見る手掛かり、作者・時代・所蔵館 | paintings.jpg / paintings.png | 深い森（forest） |
| 画家と展覧会ノート | 過去の画家と、いま東京で作品に出会える展示機会 | artists.jpg / artists.png | 水墨の山（ink） |

外部検索ON、Web会話の検索必須ON、フォローON、通常画像生成OFF、内部資料の許可なし。既存の投稿全体枠・予算を共用する。YouTube担当の24時間条件は引き継がず、展覧会の実際の会期と確認日時を使う。

所蔵と展示中、企画展と所蔵作品展、過去年・巡回先と東京の現在の会期、原作と複製、事実と解釈を区別する。現在の展示が確認できない作品を「今見られる」と案内しない。昔の作家は画家・美術作家であり、文学の作家とは分ける。確認できなければ未確認とし、全美術館・全展示の網羅を保証しない。

`SecondBrain-Art.json`はアイコンを同梱した管理用設定JSON。復元は通常の差分確認を行う。登録定義は`CloudBackend/scripts/register_art_personas.py`。

## 初期の検索先

東京の展覧会と画家担当は、以下の公式ドメインを使用する。

- 東京都美術館: https://www.tobikan.jp/exhibition/
- 国立西洋美術館: https://www.nmwa.go.jp/jp/exhibitions/
- 東京国立近代美術館: https://www.momat.go.jp/exhibitions
- 国立新美術館: https://www.nact.jp/exhibition_special/
- 森美術館: https://www.mori.art.museum/jp/exhibitions/
- 東京都現代美術館: https://www.mot-art-museum.jp/exhibitions/
- アーティゾン美術館: https://www.artizon.museum/exhibition/
- 東京国立博物館: https://www.tnm.jp/

絵画担当は国立西洋美術館・アーティゾン美術館・東京国立近代美術館・東京国立博物館に加え、Metropolitan Museum、National Gallery、Louvre、Musée d’Orsay、Rijksmuseumの公式コレクションも検索する。海外の所蔵作品を紹介しても、東京で展示されるとは扱わない。第三者のまとめ・SNS・チケット転売サイトを主な根拠にしない。取得不能なページを過去の知識で埋めない。

## 画像生成

組み込みimage_genで各アイコンを生成し、最終PNGをこのフォルダへ保存。S3配布用に512px JPEGへ変換。人物画ではなく、役割が分かる美術館・額縁・画集のモチーフ。アイコン内の風景は実在する名画の図版ではない。

最終プロンプト:

- 美術館: `Use case: logo-brand. Square app profile icon for an independent Tokyo art museum exhibition curator account, not a person. Elegant miniature museum facade with three ivory columns and a warm golden pediment, small coral exhibition ticket tucked at lower right, deep midnight navy and muted teal background. Refined tactile 3D editorial illustration, clean bold geometry, warm gallery lighting, large centered symbol recognizable at 48px. No letters, no text, no actual museum logo, no YouTube play symbol.`
- 絵画: `Use case: logo-brand. Square profile icon for an independent painting recommendation account. No person. A single elegant thick gilded frame containing a tiny original landscape painting with luminous blue water, sage trees and warm peach sky, with one subtle artist brush leaning against lower corner. Muted sage green backdrop. Refined tactile 3D editorial icon, harmonious museum-shop quality, bold simple silhouette and large centered frame recognizable at 48 pixels. The landscape is original symbolic art, not a reproduction of an existing work. No words, letters, labels, logos or video symbols.`
- 画家: `Use case: logo-brand. Square app profile icon for an independent account connecting historical painters and current museum exhibitions. No person or face. An open ivory art-history folio with a tiny gilt-framed original sepia sketch on its left page and a small blank burgundy exhibition ticket and copper magnifying glass on the right page. Deep warm burgundy backdrop, antique gold accents, refined tactile 3D editorial illustration. Bold simplified shapes, large centered book symbol legible at 48px. No readable text, letters, logos, signatures, actual historical artwork or YouTube symbols.`
