# AIブログと自動投稿の休止

## 要望と判断

SecondBrainのペルソナ自動投稿・AI派生情報としてMATCH。Git rootを確認し、CURRENT、AGENTS、CODEMAP、TESTING、OPERATIONSとADR0015を参照。既存の多数の未commit変更を保持して追記した。

## 実装

- AWS通常投稿はJST 02:00以上08:00未満に生成前休止。日次上限・5分枠は維持し、夜間分を一括生成しない。ニュース取得・明示的画像検証は従来どおり。
- 既存の類似判定で見送った人物を1時間休止。履歴3件以上なら次の担当枠を記事へ振り替え、最大6投稿を材料にする。候補文そのものは保存せず、既存投稿を使う。休止中は別人物の穴埋め生成もしない。
- 記事のJSON見出し・本文を検証してescape済みHTML化。記事確定は設定・人物のrevision確認、既存lease・JOBS・DAILY試行上限を共有。記事後は人物別6時間休止。記事は通常投稿に混在せず、ARTICLESに永続保存。
- 認証付きGET /v1/app/articlesは新しい順に10件とcursor。5つ目のAIブログタブ、空状態・通信失敗・追加読み込み・ログアウト時除去。JavaScript無効・非永続WKWebViewで本文表示。
- 公開ブログ配信・HTMLファイルexport・端末での記事永続保存・手動記事生成は今回の対象外。

## 検証

- バックエンド全75件成功（休止→記事確定のMoto transaction、scope、HTML注入escapeなどを追加）。
- build.pyとcfn-lint成功。
- 指定iPhone 17e Simulator UDIDを明示したxcodebuild build成功。初回sandboxの既存キャッシュ書込拒否後、承認された権限で成功。
- git diff --check成功。Simulatorテストは実行せず、テスト端末作成0・削除0、XCTestDevices残容量12KB。

## 未実施

AWS本番デプロイ、実機への上書き導入、画面の目視・操作確認、実OpenAI記事生成・自然発生の類似投稿後の記事作成。運用中のAWSはこの変更だけでは切り替わらない。
