# Webホームのタイムライン分離

- 要求はSecondBrainの既存Web変更としてMATCH。
- アプリ側はホームとしてAI自動投稿とWeb共有会話を取得し、読み込み済みの投稿を日時の降順で表示。2経路のcursorを独立保持し、両方の取得成功後だけ表示を確定する。
- 管理側の入口・見出しを投稿管理とし、モデル・参照元等の確認は既存管理画面へ残した。
- 投稿と会話の入力は折りたたみ、共有会話を開いた際に展開。iPhoneの日常機能を案内し、端末内だけの投稿は対象外と明記。
- 既存の未コミット変更を保持。API・権限・保存形式・iPhone実装は変更なし。
- 管理JSテスト34件成功。本番配布・実ブラウザの表示確認は未実施。Simulatorの作成・削除なし。

## 本番配布（17:13 JST）

- ユーザーの明示依頼でWebのindex.html/app.js/style.css/workspace.js/workspace-modes.jsのみS3へ配置。API・Worker・設定は更新なし。
- STS accountと既存CloudFormation Outputsを照合。旧配信物を`/private/tmp/secondbrain-web-home-20261120171320`へ退避。
- CloudFrontの5パスを無効化。配信URLから全5ファイルを取得してローカルとのバイト一致を確認。確認時invalidationはInProgress。
- 認証済みブラウザのタイムライン表示は未確認。
