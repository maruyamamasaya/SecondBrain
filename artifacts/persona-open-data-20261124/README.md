# 無料資料APIの10アカウントのアイコン

SF SymbolsとAppKitで描画する、文字・人物・提供元ロゴを含まない512px JPEG。生成画像APIは使用しない。

`render-icons.swift`で再生成する。登録定義は`CloudBackend/scripts/register_open_data_personas.py`。ファイル名は取得先のキー（chicago／cleveland／arxiv／europepmc／nasa／loc／worldbank／estat／gbif／nobel）。登録時に非公開S3の内容SHA付きキーへ保存し、再取得で照合する。

実行例: `CLANG_MODULE_CACHE_PATH=/private/tmp/secondbrain-icon-module-cache swift artifacts/persona-open-data-20261124/render-icons.swift artifacts/persona-open-data-20261124`
