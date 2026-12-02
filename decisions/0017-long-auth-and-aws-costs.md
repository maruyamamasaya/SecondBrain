# 0017: 長期ログインと所有者のAWS費用確認

- Status: Accepted
- Date: 2026-11-19

## 背景

所有者がログインを長く維持し、外部AI請求を除いたAWS利用費用をスマホから確認したい。従来の管理Webは15分tokenしか保持せず、頻繁な再ログインが必要だった。

## 判断

- access tokenは15分のまま、管理Webはrefresh tokenで30日、iPhoneは365日のログイン維持にする。新しい期間は再ログインから適用する。
- 管理Webは静的配信を維持し、refresh tokenをlocalStorageへ保存する。ブラウザ内のスクリプト侵害時に読み出され得るため、同一originのCSP・外部スクリプトなし・textContentでの描画を維持する。ログアウト時は保存削除とCognito revokeを行う。将来複数利用者へ展開する場合はHttpOnly cookieのバックエンド方式を再検討する。
- iPhoneとMacのrefresh tokenはKeychainに保持する。管理scopeとapp/notes scopeを共有しない。
- API Lambdaだけにce:GetCostAndUsageの読み取りを追加し、当月・固定アカウント・サービス別の費用を取得する。所有者だけに返し、Workerには付けない。
- Cost Explorerは呼び出し課金なので成功24時間・失敗1時間の共有キャッシュと多重取得防止を用いる。常駐サービスや新規Schedulerは作らない。
- 現在月のUnblendedCostは未確定であり、他用途を含むアカウント全体の費用。SecondBrainのタグ配賦や予測額と混同しない。外部AIの料金は扱わない。

## 費用取得方式の変更（2026-11-19）

所有者の費用最小化の希望により、画面表示に伴う期限切れ費用の自動取得を廃止。GET／運用summaryは保存済み情報だけを返し、有料照会は専用PUTの明示操作だけにする。成功24時間／失敗1時間の再利用は連打・並行操作を抑えるため維持。ログ・監視の設定は変更しない。
