# YouTube新着担当3アカウント

2026-11-22、本番へ登録済み。人物写真ではなく、赤い再生ボタンと担当モチーフを組み合わせたアイコン。

| 担当 | アイコン | ヘッダー | 初期対象 |
| --- | --- | --- | --- |
| YouTube・VTuber新着 | vtuber.jpg / vtuber.png | 夜の街（city） | 星街すいせい、兎田ぺこら、宝鐘マリン |
| YouTube・ポケモン新着 | pokemon.jpg / pokemon.png | ミントの波（mint） | ポケモン公式 |
| YouTube・歌ってみた新着 | covers.jpg / covers.png | ラベンダーの丘（lavender） | まふまふ、Ado、そらる、星街すいせい |

`registered.json`は保存後に再取得した公開設定。`SecondBrain-YouTube.json`は管理用の設定JSON（アイコンを同梱）。復元は通常の差分確認が必要。新人物の追加・保持と検索設定の正本は`CloudBackend/scripts/register_youtube_personas.py`。

初期は公開24時間以内・1000再生以上。歌ってみたは原題に「歌ってみた」「cover」「カバー」のいずれかを含む動画のみ。チャンネル・時間・最低再生数・包含語・除外語は共通のWeb設定で変更可能。

## 画像生成

組み込みimage_genを使用。各最終PNGをこのフォルダへ保存し、配布用に512px JPEGへ変換。採用しなかった人物画は使用していない。

最終プロンプト:

- VTuber: `Use case: logo-brand. Square profile icon for a Japanese VTuber YouTube discovery account. NOT a person or portrait. A bold large white play triangle on a glossy rounded red video button, with a small cyan four-point sparkle and subtle dark indigo gaming headset hugging the top corners. Dark indigo to blue background, polished clean 3D app icon, simple chunky geometric shapes, strong centered silhouette, very legible at 48 pixels. No letters, no text, no characters. This is an independent video curator, avoid exact YouTube wordmark.`
- ポケモン: `Use case: logo-brand. Square profile icon for an independent Pokemon gaming YouTube discovery account, no person. Bold large white play triangle in a glossy rounded red video button, with a small cream and dark green game controller below and tiny yellow lightning sparkle. Mint and deep emerald gradient background. Clean polished 3D app icon, simple chunky geometric forms, big centered silhouette easy to recognize at 48 pixels. No letters, no text, no Pokemon character, no pokeball, no exact YouTube wordmark. Match a polished red video button discovery icon series.`
- 歌ってみた: `Use case: logo-brand. Square profile icon for an independent Japanese YouTube cover-song discovery account. NOT a person. Large white play triangle centered in a glossy rounded red video button. Small metallic lavender microphone in lower right and one chunky white music note upper left. Rich plum to lilac gradient backdrop. Polished clean 3D app icon, bold simple geometry, coherent with a red video button and game controller icon series. Strong centered silhouette legible at 48 pixels. No text, letters, characters, or exact YouTube wordmark.`

## 参照元の確認

- 星街すいせい: https://hololive.hololivepro.com/talents/hoshimachi-suisei/ のYouTubeリンク。
- 兎田ぺこら: https://hololive.hololivepro.com/talents/usada-pekora/ のYouTubeリンク。
- ポケモン: https://www.pokemon.co.jp/cf/ の公式YouTubeリンク。
- まふまふ: https://uni-mafumafu.jp/ のチャンネルリンク。
- そらる: https://soraruru.jp/ のYouTubeリンク。
- 全7チャンネルの公開フィードを実取得し、発信者名・チャンネルIDを照合。ハンドルから取得した最初のchannelIdをそのまま採用すると別チャンネルになる例を確認したため、本人サイトとの照合後に初期値を確定した。
