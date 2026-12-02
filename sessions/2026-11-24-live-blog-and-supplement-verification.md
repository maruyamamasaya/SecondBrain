# ミオの記事保存と資料補足後の投稿を実確認

## ミオの記事保存

本人から両方を実際に1回成功まで確認する依頼を受け、既存SecondBrainの運用検証としてMATCH。Git root・CURRENT・運用・対象生成経路を確認。最新本番Worker ZIPを取得しSHA一致を検証したうえで、所有者AWS認証を使う一回限りのプロセスから既存生成・保存処理を実行した。Lambda配布コードや設定は変更していない。

本日のBLOG_DAILYは画像disabled失敗3回で未公開だった。本人の追加実行依頼として、プロセス内だけ上限4・重複しない検証slot・ミオ指定にし、保存済みattemptsを減らさず4回目を加算した。予算・共通lease・人物revision・フォロー・重複公開条件は維持。初回の接続設定不足NoRegionErrorは予約前に停止し、課金・試行加算なし。既定AWS sessionを同じ認証sessionへ設定して実行した。

2026-11-24 13:41:03 JST、記事「止まっているのではなく、分けて見るべき運用の現在地」を保存。ID `332d93b6-c4aa-5786-8648-6ad89de271d1`、imageState=disabled、headerImageなし・POST_MEDIAなし。HTML全体2,054文字（タグ等を含む）。ARTICLES保存とBLOG_DAILY published=true・articleId一致、attempts=4を確認。画像生成呼出しなし。本文生成は実OpenAI API HTTP200・completed、usage記録あり。

## 資料補足後の投稿

「科学通信のルカ」の最新未紹介資料が薄いこと、既存事前待機条件で見送りにならないことを読取確認。通常カーソルを動かさず今回担当だけ指定し、JST日付・時刻・日次枠は実値、独立検証slotで一回実行。保存済み人物・資料・待機判定・重複検査・月次予算・共通leaseを保持。

13:41:44 JST、融雪剤散布とアリの食性変化について本文491文字の投稿を保存。ID `8593f0f4-cfb0-5561-ad95-b8df83af5b9b`。補足検索1回で京都大学の一次資料1件を取得し、起点のYahoo!ニュース科学の参照と合わせて2出典。本文生成・既存の参照画像選別もHTTP200・completed。JOBS=posted、POSTS・PERSONA_HISTORY一致、externalSearch usageありを確認。SOURCE_EVIDENCE=ready、補足1件・21,600秒の共有cacheも確認。

## 読み戻しと境界

既存本番API Lambdaへ所有者claims付きIAM invokeでGET /v1/articles・/v1/postsを行い、双方HTTP200・今回IDが一覧に含まれることを確認。GatewayのJWT検証とブラウザ描画は今回試していない。検証lease解放・Worker配布SHA不変も確認。新規定期実行、IAM変更、counterリセット、commit/pushなし。日次記事の通常上限3回は不変で、本日は公開済みとして追加生成を抑止する。

証跡・一回実行スクリプトはGit対象外の`CloudBackend/.local/live-save-verification-20261124/`。追加の単体テスト対象となる配布ソース変更なし。git diff --check成功。iOS／Simulator／XCTestDevices不使用、作成・削除0。
