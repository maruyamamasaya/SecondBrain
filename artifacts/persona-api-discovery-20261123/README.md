# 公開APIの4人と抽象アイコン

imagegenスキルの組み込み`image_gen`で1点ずつ生成。人物・顔・文字・ロゴなし。円形表示に合わせた余白を取り、配信用JPEGは512px・256KB未満。PNGの生成原本とJPEGの両方を保存する。

| 名前 | API | アイコン |
| --- | --- | --- |
| 文化の標本室 | Europeana SPARQL | culture.png / culture.jpg：鉱物のような文化の標本 |
| 新刊の余白 | 国立国会図書館サーチ SRU | books.png / books.jpg：開く紙と小さな芽 |
| 音楽の系譜 | MusicBrainz | music.png / music.jpg：重なる音の波 |
| 研究の窓 | OpenAlex | research.png / research.jpg：光の窓とプリズム |

最終プロンプト全文は`prompts.json`。標準の組み込み生成経路を使い、CLI/APIによる画像生成は使っていない。PNGは編集せず保存し、配信用JPEGへの形式変換・縮小だけをsipsで行う。

設定の正本は`CloudBackend/scripts/register_api_discovery_personas.py`。既存人物を上書きせず、安定UUIDの新規4人・フォロー・人数を条件付きtransactionで登録する。
