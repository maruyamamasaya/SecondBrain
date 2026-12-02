# 管理Webの人物別投稿と詳細

SecondBrainの既存管理Web拡張としてMATCH。Git root・CURRENT・関連API/Worker・出典形式・画像権限とテストを照合。別作業のブログ画像変更を含む未commit変更を保持。

## 実装

- 投稿一覧を人物IDで絞り込み、既存cursorで50件ずつ追加。投稿IDで重複排除し、現在人物一覧にない投稿者も選択肢へ残す。絞り込みが読込済み分のみであること、件数・未読込を明示。
- 「詳細を見る」で本文・投稿時刻・画像・保存された出典抜粋/ID/SHA/URL・モデル・本文入出力tokenとusage/imageUsageを表示。使用量の詳細は折りたたみ。参照なし／未記録を明示。HTMLとして解釈せずtextContentを利用。リンクはHTTPSかつ埋め込み認証なしに限定。
- 管理GET /v1/post-images/{id}/{index}はadmin認証後に既存app画像読取へ委譲。Gatewayの既存admin catchallを使いIaC変更なし。確定画像metadata・media固定キー・容量・SHA検証とS3非公開を維持。
- 詳細を開く時だけ最大4枚を取得し、閉じた後は古い応答を描画しない。画像取得失敗時の再取得ボタン。認証失効時は詳細を閉じる。閲覧で生成や設定変更、POST_VIEWS加算を起動しない。

## 検証・配布

JS10件（新規posts3件＋履歴4＋認証3）、node --check、git diff --check成功。画像の所有者・scope・書込/範囲外/未保存拒否、改ざんSHA検出、app画像との同一性・非生成のバックエンドテストを追加。

作業ツリーの初回全87テストは追加テストのPUT拒否期待403→実際400を訂正したほか、別作業中のmedia.pyのブログ予算変更と旧テスト2件が不整合。今回その変更は修正・配布せず、最新本番ZIPに今回のAPI委譲差分だけを適用した。配布物の対象12テストと全87テストが成功。

API専用Change SetはApiFunctionとIntegrationのみ。本番の他更新がないことを直前照合して適用、UPDATE_COMPLETE・CodeSha256一致・Worker CodeKey保持を確認。API ZIP SHA-256: d1b3b818c1ac211a5b5366aa690c1b0b5e38d4f684ea0456bdb67a7f28f18ea2。HTML/JS/CSSをS3配置・CloudFront更新。

本番Chromeで人物フィルター（リラ2件/50件）、投稿詳細、画像なし/予算到達、本文入出力tokenを確認。画像付きリラ投稿の認証取得・naturalWidth1024と実表示を確認。過去投稿を50→100→150→200件へ追加し、参照あり27件から公式ニュースの保存済み抜粋・URL・ID/SHA、使用量詳細を確認。350px幅のdialog横見切れなし、viewport復帰、閉じる成功。生成・保存・削除は行わず。
画面記録:
- /private/tmp/secondbrain-workspace-deploy/admin-post-image.jpg
- /private/tmp/secondbrain-workspace-deploy/admin-post-sources.jpg

iOS build・Simulator未使用。テスト端末作成／削除0件。XCTestDevices容量は未計測。
