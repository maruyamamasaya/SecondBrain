# Webの同梱アイコン素材

- 操作アイコン：Lucide公式リポジトリから取得。固定コミットとファイル名の対応は`lucide-source.json`、ISC／MITの全文は`LUCIDE-LICENSE.txt`を参照。
- AWS：AWS Architecture Icons公式ページの2026年7月31日パッケージから必要なサービスSVG12点だけを取得。元URL・ZIP内のパスは`aws-source.json`へ記録。公式の形状・配色を保持して構成図とサービス説明に使用する。
- 出典：https://lucide.dev/license 、https://aws.amazon.com/architecture/icons/
- 取得日：2026-11-22。

`python3 CloudBackend/scripts/embed_web_icons.py`で`admin/index.html`のSVG定義・静的アイコンと`admin/icons.js`・`admin/icon-licenses.txt`を生成する。`--admin-dir`で本番基準の候補ディレクトリにも適用可能。画像本体はHTMLへ埋め込むため、表示時に外部サイトへアイコン取得を要求しない。
