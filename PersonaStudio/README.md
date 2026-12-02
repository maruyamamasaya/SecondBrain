# SecondBrain AI設定JSON編集（旧互換ツール）

macOS 13以降で動くSwiftUI製のJSONドキュメントアプリ。SecondBrainのThoughtCoreと同じ型・読み込み検証を使う。

## 起動

`./PersonaStudio/build-app.sh` で `artifacts/PersonaStudio.app` を作成する。Finderからアプリを開く。開発時は `swift run --package-path PersonaStudio PersonaStudio` でも起動できる。

## 使い方

- 「ファイル → 開く」で既存のAI設定JSONを開く。複数のファイルを別ウインドウで編集できる。
- 左の＋で新規作成し、名前、@ID、役割、指示、詳細項目、資料参照、ニュースの関心分野を編集する。無効化は「有効」をオフにする。
- アイコンは画像を選んで設定する。中央を正方形に切り出して512pxのJPEGとしてJSONに含める。
- 「ファイル → 保存」でJSONを保存する。元ファイルを残す場合は「ファイル → 複製」で別ファイルにする。
- このツールは旧iPhone用の設定JSON編集を目的に保持しています。現行iPhoneにはJSON取込の入口がありません。通常のAI設定編集と設定JSONの書き出し・復元は管理Webを使用してください。旧JSONと管理Webの専用形式は異なるため、そのまま取り込めるとは扱いません。
- iCloud資料のフォルダはiPhone側で選択する。

@IDの重複、形式、キャラクター項目の入力制限などは保存時にiPhoneと同じ検証で確認する。AIの生成設定はOpenAIで読み書きする。
