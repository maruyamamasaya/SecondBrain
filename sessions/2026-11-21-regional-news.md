# 鹿児島・品川区の公式ニュース担当（本番登録済み）

## 要求と境界

- SecondBrainの公開情報・AI人物追加でMATCH。Git root確認済み。既存の未コミット変更を保持。
- 鹿児島は県内全域・離島を対象に噴火／降灰・気象／防災・行政を優先。品川区は別の追加担当。
- 画像URLの拡張は同じworkspaceで進行する別チャット「ニュース投稿で実際の画像を参照」と競合を確認。本人がチャット間連携と本番反映を明示許可。画像実装はそのチャットへ集約し、こちらの重複実装だけを撤去した。

## 実装

- `register_regional_personas.py`: 「鹿児島だよりのなぎ」「品川くらし便のまち」。安定UUID・公式domain検索・外部検索必須のWeb会話・画像生成OFF・共通の原子的登録とフォローON。再登録は既存設定・フォローを保持。
- `public_feed_sources.json`: 県新着／県防災／鹿児島市／品川区、気象庁の鹿児島定時・随時・火山、東京都定時／東京地方随時の9配信を追加、合計37。
- `public_feeds.py`: 地域・火山タイトルの絞込を最新8件切出より先に実施。Atom authorも地域判定に含む。同一URL・同一HTTP validatorを1refresh内で共有し、同じ大きな気象庁feedの重複取得を抑制。取得上限5MB・no redirect・参照2件を維持。参照抜粋へ原文URL追加。
- 東京都の定時概況は島しょ部も含む広域資料。品川区だけの予報と断言せず、原文で適用地域を確認する指示。随時feedで東京地方の情報がなければ0件を正常とする。
- 人数上限60→64、domain/service/persona_backupの境界表示と境界テストを更新。1,000人目標の実装ではない。

## 検証・配布待ち

- 公開feed回帰10件、地域・登録・HTTP共有9件、音楽人物の登録境界3件、backup8件、アニメ人物の上限／登録回帰3件成功。
- 最終9配信の実取得成功。8配信は各4〜8件、東京地方の随時配信は対象期間0件（東京都の定時配信は8件）。本番は60人・新規2人未登録をplan確認。
- 公式実データの取得プレビューは`CloudBackend/.local/regional-release/feed-preview.json`（個別記事全文は保存しない）。
- 現行本番退避`CloudBackend/.local/regional-before/`、地域変更のみの検証用ZIP`regional-release/`。**このZIPは同時進行中の画像対応を含まないためそのまま配布しない。**
- 画像対応チャットが最新本番の診断修正も保持してAPI/Worker/Web統合配布。UPDATE_COMPLETE、配布37配信・上限64・画像module存在をこちらでも確認。
- AWSセッション期限切れを既存プロフィールの通常ログイン更新で解消。2人を原子的に登録して計62人。公式domain・feedIDs・Web検索必須・フォローONを再取得照合。
- 専用Workerの直接Invokeはdeployerに権限がなく拒否。権限は変更せず、既存Web管理の更新操作または通常Schedulerで取得し、読み取り確認する。
- Simulator／XCTestDevices作成・削除0、XCTestDevices残容量12KB。iOSビルド・端末確認は画像対応側と調整。端末データ取得・初期化なし。


## 本番確認完了

- 最終UPDATE_COMPLETE、配布37配信・上限64・画像module存在を再確認。
- 定期取得が2026-11-21 23:08:51 JSTに地域9配信を保存。全9件state=ok、計60見出し（県防災4件、東京地方随時0件、残り7配信各8件）。0件は警報なしの保証ではない。
- DynamoDB Queryもdeployerには未許可のため、許可済みGetItemで地域9項目だけを読み取り、同じ参照選択コードへ渡してなぎ／まち各2根拠・担当範囲の分離を確認。権限拡張や別role利用は行っていない。これは保存済み公開データでの再現検証で、有料の実生成・Web会話実回答の検証ではない。
- 確認receiptは`CloudBackend/.local/regional-release/production-verification.json`、登録receiptは`CloudBackend/.local/regional-registration/result.json`。最終人数62・既存人物保持。
- 連携先で本番WebのAI62人・地域担当2人の一覧表示を確認。iPhone同期、新担当の実生成品質は未確認。画像URL対応とiPhoneビルドの詳細は画像対応sessionを参照。commit/pushなし。

- 画像対応側の後続更新でpublicFeedSourceIdsを持つ気象・行政担当も画像生成禁止に補強しUPDATE_COMPLETE。地域設定・登録内容は保持。
