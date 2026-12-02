# ニュース・美術の画像選別を実APIで確認

本人の「実際にニュースと美術系のAIで、ちゃんと意図した画像を拾えているか確認して」に基づく調査。SecondBrainとしてMATCH、Git root・CURRENT・直前の本番反映sessionとコードを確認。ニュース系／美術系を別々に判定した。

## 検証の境界

11:30時点の本番Worker ZIPは直前配布物とSHA一致。反映後の定期実行2件は正常な話題なし／重複見送りで、新しい画像選別例がまだなかった。このため、保存済み実投稿の本文・出典・実ペルソナ設定を入力に、画像選別だけを本番モデルgpt-5.6-lunaで再実行。通常の投稿を手動生成・公開した検証ではない。

既存の本人AWS sessionでコードと既存データを読み取り、共有WORKER_LEASEを条件付き取得。本番と同じrequest_openai／月次Tracker／診断保存・usage精算を使用。秘密値はコードやstdoutへ出さず、実行後に自分のleaseを解放した。既存投稿・人物設定は変更せず、公開検証投稿0件。IAM policy変更なし。

## ニュース系

ナビィの保存済み投稿`7422e267-e3e6-5d0d-afb3-3a315bb15f96`を使用。本文はパープレキシティの解説で、候補に関係するITmedia記事と無関係なTシャツ記事が混ざっていた。

[実記事](https://www.itmedia.co.jp/news/article/2611/23/2000003394/)の共有画像は実際の推移グラフで、本文の装飾的タイトル画像と区別して目視確認。APIは候補0のグラフ1枚だけ採用、無関係なTシャツ画像0枚。更新前・修正後・更新済み本番ZIPの3回とも同じ採用結果。2枚へ無理に増やしていない。

## 美術系

絵画のよりみちの保存済み投稿`48fd9b55-f905-5eff-8df2-fc585963a3b2`を使用。紹介はフェルメール《水差しを持つ若い女性》。候補出典に無関係なレオナルド作品の別記事が含まれていた。

更新前は設定domainのmetmuseum.org／nationalgallery.org.ukに対し、実URLのwww付きhostを除外しており、画像候補0・API未呼出し。これは取得漏れであり「AIが画像不要と判断した」わけではない。

取得hostのwww有無だけを同一視する修正と、Metの公式Collection APIによる作品取得を追加。作品ページID437881を[公式API](https://collectionapi.metmuseum.org/public/collection/v1/objects/437881)へ照合し、isPublicDomain=true、作品名・作者・年代と公式primaryImageSmallを取得。修正後APIは[公式作品画像](https://images.metmuseum.org/CRDImages/ep/web-large/DP353257.jpg)1枚を採用、別のレオナルド作品0枚。最終の更新済み本番ZIP再取得後も同じ結果。Chromeで画像555×624の読込と実際のフェルメール作品を目視確認した。端末の直接HTTP取得では画像URLが200のHTML制限ページになる例もあり、HTTP200だけで成功と判定していない。

画家と展覧会ノートの保存済み投稿`36a62a76-adbd-567f-a06f-fda7b279e84a`は[工藤甲人展の案内](https://www.nact.jp/artcommons/user/detail/82674)を参照。案内ページに作品図版がなく、もう一つの東京国立近代美術館トップページの候補にはサイト共通画像しかなく、画像入力APIはHTTP400で失敗。この例は画像なし・未成功として扱う。403等の取得制限も確認。取得できていない状態を「適切に不採用」と言い換えない。作品画像を必ず取得できる保証や、全美術担当の自然発生投稿での成功とは区別する。

## 修正・本番反映

- article_host_allowedを追加。設定hostのwww有無だけ同一視し、任意subdomainや偽装suffixは許可しない。
- Metの個別作品URLだけを公式Collection APIの固定endpointへ変換し、作品ID・isPublicDomain・公式画像host・応答サイズ・3秒timeout・転送禁止を検証。別作品や非公開図版に置き換えない。仕様は[公式API文書](https://metmuseum.github.io/)で確認。
- API／Workerそれぞれ最新ZIPを退避し、news_images.pyだけを変更。他のローカル並行変更、特にis_newsのeditorial追加は本番の旧実装を保持して含めていない。
- 正式変更セット`image-quality-fix-20261123-8f870af8`。CodeKey／ApiCodeKey以外はUsePreviousValue、UsePreviousTemplate。全Replacement=false。両Lambda Code以外はARNのDynamic再評価のみ。
- 2026-11-23 11:40 JST更新。UPDATE_COMPLETE、API／WorkerともActive／Successful、候補ZIPとのSHA一致。Web配布・人物設定データ変更なし。
- 更新済み本番Workerを再ダウンロードしてSHA一致検証後、同じコードから最終ニュース・絵画の実API2件を再実行し、両HTTP200・意図した画像各1枚を確認。

## 検証・課金記録

候補の画像関連14件成功。ファイル全体には並行作業が追加したNewsGenerationHardStopTestsがあり、15件中その1件はeditorialの旧本番仕様により失敗。同じテストを変更前の本番ZIPへ当てても同じ失敗を再現し、今回の回帰ではない。無関係な修正を混ぜなかった。

実APIはbaseline1件、修正後3件、反映後2件の計6件。診断6件の保存を照合し、5件completed／HTTP200、1件failed／HTTP400。画像取得400のusageは不明として既存台帳のunknownCallsに残し、0へ改変していない。月次制限は既存設定OFF、最後のpendingIdなし、検証lease解放済み。

実APIのownerは`image-quality-20261123T023439-5b85a0`、`image-quality-20261123T023527-8f6308`、`image-quality-20261123T024111-3cbc4c`。本文・画像・候補と採否の個別証跡は非公開の`CloudBackend/.local/image-selection-quality/`、修正ZIP・差分・変更セット・検証は同配下release/。秘密値や認証tokenは含めていない。Xcode／Simulatorは使わず、テスト端末作成／削除0、容量未計測。

## 結論

ニュースの図表採用・無関係商品画像の除外、絵画の一致作品採用・別作品除外は実APIで確認できた。美術の取得漏れ2経路を修正して本番へ反映済み。画家と展覧会ノートの参照先には作品図版なし・取得制限の未成功例が残るため、全件で意図どおり取得できているとは結論しない。
