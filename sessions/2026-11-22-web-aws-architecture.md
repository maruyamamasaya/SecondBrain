# Web版のAWS構成説明

- 判定MATCH。Git root、CURRENT、AGENTS、用語、CODEMAP、TESTING、OPERATIONS、既存構成図、IaCとWeb会話の非同期起動実装を確認。
- システム構成へWeb配信・Cognito認証・API・DynamoDB保存・Workerの非同期返信・自動生成・資料／画像取得の経路を追記。週次ニュースの起動時刻、AIアイコン、ニュース画像の外部URL参照を補足。フレイバーテキストを削除。
- 検証：ナビ関連6件成功。HTML解析・ID重複なし、構成パネル以外の本番HTML一致を確認。本番配信HTMLと配布物のcmp成功。ブラウザ目視は未実施。
- 本番のindex.htmlを退避して構成部分だけ差し替え。API・Worker・IaC・設定・別作業の未配布差分は配布していない。退避先：`/private/tmp/secondbrain-architecture-20261122`。CloudFront invalidation：`IF0DSWEIZUONMGI5QSU1KIKRJF`。
- iOS検証・XCTestなし。テスト端末作成0／削除0、XCTestDevices未使用・容量未測定。

## 本番ブラウザ表示確認

- 2026-11-22、既存Chromeの本番ログイン済みタブで`#/settings/architecture`を開き、構成図、追記した操作・処理経路、AWSサービス、週次ニュースの時刻、保存先をスクロールして目視確認。
- 現在のviewport 2400 CSS pxで横幅とdocument scrollWidthが一致し、横はみ出しなし。本文15px、項目見出し・区切り線・余白・折り返しを確認。文字の重なり・欠けなし。長い処理経路は横長の文章になるが、項目ごとに分離され読める状態。
- 画面幅変更・設定保存・生成・費用取得・再配布は行っていない。狭幅は今回の確認対象外。構成画面を開いたまま終了。
