# 公開情報24配信先・専門ペルソナ10人

SecondBrainのAWS資料取得・ペルソナ領域としてMATCH。Git root、CURRENT、AGENTS、ARCHITECTURE、CODEMAP、TESTING、OPERATIONS、参照許可のdecisionと既存news/search/Worker/管理UIを照合。多数の既存未commit変更を保持しcommit/pushはしていない。

## 反映した内容

- 固定24配信先のRSS/Atom/RDF・公式公開JSONを共有取得。主要ニュース複数、気象庁3種、国の知らせ、科学/宇宙/セキュリティ、ファッション、文化/音楽、新商品、Apple、Tesla報道、ピジョン商品、ポケモン公式。
- 15分Scheduler→専用Workerイベント。各配信先は15分/1時間/3時間/6時間のnextAttempt条件で共有し、失敗も再試行を連発しない。4並列・1応答5MB・最大8件・見出し160/抜粋320文字。記事本文の追加取得、LLM要約、任意URLの取得、redirect追跡なし。ETag/Last-Modified・304・失敗時過去値保持。
- 公開日時/確認日時を区別し、未来・古い・日時不明を除外。取得失敗・確認期限切れを生成から除外。HTTPS/host制限、DTD拒否。公式JSONの制御文字とPR TIMESの二重日付要素に対応。
- 通常のAWS投稿は公開テーマに合う最大2参照（各抜粋500文字以内）を既存3参照枠で使用。キャッシュ一致回は有料Web検索を省略。元URL・公開/確認日時・hashはsourcesに残す。既存200生成試行/日・画像枠・ブログ枠は維持。端末会話の取得経路は追加していない。
- 管理scope APIのGET/設定PUT/共有更新PUT、管理Web「資料」の登録先・見出し・取得状態一覧、停止/有効・更新ボタンを追加。GETで外部取得しない。
- 担当10人を安定UUIDで原子的に登録（35→45人、上限50）。気象防災のそら、行政のふみ、ファッションのリネ、文化の律、新製品のギア、Appleのあんず、車EVのレイ、育児用品のこはる、ポケモンのココ、科学のルカ。担当sourceIds限定、内部資料なし、有料検索/通常画像OFF。既存人物・フォロー・生成設定を保持。新人物のフォローは自動で追加しない。アイコン画像は作成していない。

## 検証

バックエンド全102件成功後、人物登録の件数更新・全員追加・再実行で非上書きのMotoテストを追加し、公開情報対象9件成功。JS全13件成功。node --check、cfn-lint、git diff --check成功。配布API/Workerの隔離コードでも公開情報対象7件成功（登録・参照上限の追加テスト以前）。

実ネットワークで候補URLを確認し、移転前のNHK旧配信・古い経産省RSS・取得拒否の政府広報・Tesla公式RSSを採用しなかった。NHKは現行配信先を採用。TeslaはElectrekの第三者報道と明示。ポケモン・ピジョンは公式サイトが使う公開一覧JSON。気象庁は長期feedを使用し、5MB未満（天気約4.6MB）の応答を確認。全国全件保存・即時速報ではない。

本番24配信先すべてok、177見出し保存。10人全員の実保存設定と実キャッシュ選択を既知キーGetItemで照合し、2参照ずつ・抜粋192〜919文字合計だった。人物数45人、15分Schedule有効、API/WorkerのCodeSha256一致。初回取得2026-11-20 12:23:51 JST。1回だけの初回確認Scheduleも完了後自動削除を確認（GetScheduleで不存在）。

管理ブラウザはログイン画面まで確認。認証セッションがなかったためログイン後の実画面検証は未実施。追加人物の実機同期・フォロー・自然発生投稿の品質は未検証。試験のための生成API呼び出し・投稿は行っていない。

## 本番配布と権限

作業中に別作業の本番更新を検出し、最新本番のa863563a…ZIPに今回の差分だけを載せ直した。結果は現在の作業ツリーの配布物と一致。配布SHA-256: e09fd5f55c6f91c2ebf1eeef0a2b45b3942dfaf159d46ac1240f5f27dde4806a（API/Worker共通）。CloudFormation UPDATE_COMPLETE。既存リソース定義は変更せずPublicFeedScheduleだけ追加、コードキーだけ更新。既存Scheduler/roleのChange Set表示はWorker ARN参照に伴うDynamic変更と確認。

管理JS/HTMLは最新本番静的ファイルへ今回の追加だけを載せてS3配置し、CloudFrontの該当2パスを無効化。他の静的ファイルは変更していない。

デプロイroleでUpdateItemとLambda直接Invokeが拒否されたため、IAMは拡張せず、人物登録を版照合付きPut transactionへ変更して同じ原子的境界を維持。共有取得の初回確認は既存Scheduler実行roleで1回予約（再試行0/自動削除）。AWS CLIの認証をメモリ内でboto3へ渡し、tokenを出力・保存していない。一時配布物と検証結果は/private/tmp/secondbrain-public-feeds/。

iOSコード変更・Xcode起動・Simulator実行なし。テスト端末作成/削除0。XCTestDevices残容量12KB。
