# 専属解説AIの抽象アイコン

imagegenスキルの組み込みimage_genで各1点ずつ生成。人物・顔・文字なしの立体的な抽象記号。円形表示向けの余白を持ち、原本PNGを保存した上でsipsにより配信用512px JPEGへ変換した。生成プロンプト全文は`prompts.json`。

| 専属解説AI | 元担当 | アイコン |
| --- | --- | --- |
| 文化の深層 | 文化の標本室 | culture.png / culture.jpg：文化の層をつなぐ光 |
| 読書の思索室 | 新刊の余白 | books.png / books.jpg：問いが開く紙の螺旋 |
| 音の構造室 | 音楽の系譜 | music.png / music.jpg：共鳴する帯と円 |
| 研究の翻訳室 | 研究の窓 | research.png / research.jpg：複雑な知識を明瞭な光へ |

設定は`CloudBackend/scripts/register_knowledge_commentators.py`。通常の単独自動投稿から除外し、対応する元担当の投稿へ1回だけ時間差で解説返信する。実在の学位・所属・研究歴を装う人物像ではなく、研究を踏まえた専門的な説明を担うAIとして設定する。
