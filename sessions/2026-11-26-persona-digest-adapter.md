# ISS-022 読取りアダプターと原子的予約（2026-11-26・未配布/未稼働）

## 実装上の事実

`service.route` の既存所有者管理経路に `GET /v1/persona-daily-digest?day=YYYY-MM-DD` を4行で追加。既存 `api` の所有者認証とadmin scopeを通り、既存JWT wildcard routeを使う構成のためIaCは変更しない。ソースだけの変更で、本番へ配布していない。

`persona_digest_adapter.collect` は注入されたservice境界を使う。PERSONASはid/name/enabled、POSTSはid/personaId/createdAt/testRun/deleted/visibilityだけのProjectionExpressionでqueryし、body・archive・資料本文・キー値を要求しない。通常POSTSは保存transaction後のAI投稿の正本として扱い、workspaceや個人メモやARTICLESは読まない。記事を件数へ加える実装ではない。削除・テスト・明示的な非公開/draftは除外する。ここでいう公開はアプリ内の確定投稿区分でありインターネット公開とは異なる。公開おすすめの許可は別途明示が必要。

JST対象日末より前を新しい順で最大20ページ×100件。対象日を取り切るまでは件数を確定せず、途中失敗・上限はcount=null。過去分も同じ上限内で読取り、最終確定投稿時刻を人物別に返す。対象日より古い記録へ到達して期間完了を確認しても、最終投稿が未発見の人物についてはさらに過去を探す。末尾到達でなければ未発見を「記録なし」にしない。時間比較はtimezone必須、最終時刻はUTCへ正規化。現在カタログにない削除済み人物や過去の名称は復元しない。カタログ未完了はcatalogComplete=falseで示す。完全な過去snapshotを保証するDBトランザクションではないため、過去データ変更中の集計にはこの限界がある。

SYSTEM/SETTINGSとPERSONA_FOLLOWSの既存getを使い、現在の設定上の休止(paused)、フォロー対象外(not_followed)、設定上有効(enabled)、取得失敗(unknown)を区別する。enabledは実稼働成功を意味しない。過去対象日の休止履歴を推測しない。深夜休止・予算・キー有無・最終発火・見送りは既存のoperation_summary/worker固定stateが別の診断信号であり、本アダプターはSecretsやログを読まない。

## おすすめ接続口

`public_candidates`引数は、投稿IDと明示的public=true、publicTitle、publicDescriptionだけの既存公開選別済み投影を受け取る。対象日の確定投稿IDと突合し、未確定・別日の候補は使わない。本文・sourcesからの抽出や有料AIは足さない。管理GETでは現時点で候補を渡さないため0件・不足3件になる。既存投稿のpublicTitle/Descriptionは一般には存在しないため、利用可能な既存公開候補の取得元は引き続き未確定。本人Chat受け口側が公開候補を安全に渡せる場合だけ接続可能。候補が0–2件なら不足数を明記し、全文・メモで補わない。

## 原子的予約

`digest_reservation` は呼出側から渡されたSQLite接続上に主キーが期間hashの台帳を作る。owner/space/day/versionが同じ場合、INSERT OR IGNOREで同時予約は1件のみ。勝者だけ予約tokenを受け取り、同tokenのreserved行だけsentへ更新可能。別接続・再起動後でも予約済みはhold。予約の自動期限切れや自動再送なし。送信成否不明はholdのまま人手確認する。実配信と台帳のexactly-onceは保証しない。実Chat送信・実台帳ファイルの作成はしていない。実台帳を置く場合は本人専用の永続領域と権限制限、単一共有DBへの全送信者の接続が必要。異なるDBを用意すると重複防止できない。LambdaにSQLiteを配置したりIAMを変更する実装ではない。

## 原因切り分けの進捗

コードの既存operation_summaryはdisabled/quiet_hours/missing_key/no_persona/daily_limit/月次予算/persona_restを分け、直近成功・失敗・ジョブ・leaseを返す。workerはnot_due/resting/duplicate_or_limit/資料不足/重複等を区別する。今回の件数と最終投稿時刻は「出力が止まっているか」の材料になるが、現在の本番Scheduler/キー有無/実発火/診断結果を取得していないため実原因は未確定。新規生成で調べる必要はなく、次段階は許可済みの所有者読取りでこの診断と件数を照合する。未配布のGETを本番で呼ぶ手順を実施済みとは扱わない。

## 検証

標準Pythonで `test_digest_adapter.py` 5件＋`test_daily_persona_digest.py` 5件、計10件成功。固定ページの合成service、実route関数のAST隔離実行、一時ディレクトリのSQLiteのみ。JST/ページ境界、0/未取得、最終時刻、設定休止、公開候補なし、本文投影なし、不足表示、異なる2接続の並列予約で勝者1件・偽token拒否・sent後再予約不可を確認。AST隔離はroute委譲の検証で、AWS認証のE2E検証ではない。実AWSアクセス、有料生成、本番スケジュール、実送信、実台帳、iPhone参照なし。既存差分を保持。iOSテストなし、端末作成/削除0、XCTestDevices容量の取得対象外。
