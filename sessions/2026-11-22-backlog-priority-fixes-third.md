# 残課題の追加修正・第3回（2026-11-22・未検証）

## 範囲

「残っている課題を修正」の継続依頼に対応。SecondBrainの品質課題としてMATCH。テスト後回しの指示を維持。Git root、CURRENT、AGENTS、CODEMAP、TESTING、OPERATIONS、前回記録、実装と関連テストの場所を確認。既存・並行変更を保持し、具体的な不具合をP1優先で修正した。テスト・build・構文検査・ブラウザ／Simulator／実機操作・AWS照会・配布なし。

## 修正

| 優先度・ID | 発見した経路 | 修正 |
| --- | --- | --- |
| P1・WEB-UI-09／13 | 古いrefreshの400／401が、通信中に成立した新ログインもclearする。古いfinallyが新refreshの共有Promiseを解除する | auth.jsのsave／clearで世代を進め、HTTP成功／失敗・JSON後に世代とrefresh tokenを照合。finallyは自分のPromiseだけ解除する。通常の同時refresh共有と通信断時のtoken保持は維持 |
| P1・WEB-UI-07／12 | 共通APIがJSON解析後に401を処理するため、空やHTMLの401で再ログインへ戻れない。書込成功後の不正応答も構文エラーになる | 401は本文解析前に処理。JSON解析失敗はGETの再取得と、書込結果未確認（再送せず一覧確認）を分けた日本語エラーへ。書込の自動再送は追加しない |
| P1・PERF-08／PERF-QA-06／MAINT-02 | Web投稿／会話同期の失敗はローカル変数に入るだけで未表示。レター同期・backup失敗も最終的に全体成功と表示し得る | 個別警告を集約し「同期は一部未完了」と表示。Web追加件数は正常終了時だけ確定、途中失敗を0件とは表示しない。保存後の画面取得失敗を未保存と扱わない。cursor・保存transactionは変更しない |
| P1・PERF-02／PERF-QA-06 | ホーム更新だけThoughtTimelineの既定30件で再作成し、追加読込済みの範囲を縮める | 更新直前の読込件数をinitialCountとして引き継ぐ。既存の世代・投稿配列照合による競合破棄は維持。ピクセル単位の読書位置復元を保証する変更ではない |
| P2・IOS-QA-07／08、SYNC-QA-01 | AIブログの応答はsignedInのBoolだけで判定し、ログアウト→再ログインで古い一覧・画像が反映される。旧finallyが新読込のloadingを解除する | session・一覧読込世代を照合。認証変更で一覧／画像／cursor／error／loadingと詳細NavigationStackをリセット。画像もsession・現在の画像hash・取消を照合し、hash変更時のcacheを無効化して再取得 |

## 後日の一括確認

- `CloudBackend/tests/test_admin_auth.cjs`：旧refreshを保留→clear／新save→旧400／401／成功／JSONを解放、新token保持。旧finallyが新refreshを解除しない。通常の同時更新・offline・invalid_grantの既存境界。
- `test_admin_api_retry.cjs`／`test_admin_ui_safety.cjs`：空／HTMLの401で認証終了、不正JSONのGETとPOST／PUT／DELETEの案内、書込の自動再送なし、旧sessionの応答が新ログインを消さない。HTTP成功でも応答不明なら保存成功とは断定しない。
- PERF-QA-06：Web同期だけ失敗、レターだけ失敗、rolling backupだけ失敗、画面反映だけ失敗と複数失敗。保存済み投稿・cursorを保持し、表示が全体成功にならず、Web途中取込の追加数が未確定となること。完全成功時の件数も確認。
- PERF-02：60／90件追加読込後のホーム更新・同期あり更新、末尾の投稿と件数・hasMore、更新と追加取得／保存／検索の競合。新規投稿や削除がある場合の表示件数を確認。
- IOS-QA-07／08：ブログ一覧／追加取得／画像取得を保留してログアウト→再ログイン。旧応答・旧エラー・旧finallyを反映しない。詳細表示中のログアウト、同一記事の画像hash変更、画像再試行とcancel、通常ページング、目次の実操作。実機／VoiceOverは既存キューで継続。

今回、テストコードの追加・実行は後回し。既存のUI／backend失敗は解消扱いにしない。同期失敗後の自動確認間隔は既存どおりで、通知だけで即時再通信を増やさない。送信済み書込の取消・全同期の原子性・複数利用者・反応同期・削除通知／ごみ箱・規模拡大等は実装済みと扱わない。

## 作業記録

アプリ・Webの上記コードと課題表・CURRENT・本記録を更新。差分の読取と空白確認のみ。テスト端末作成0／削除0、XCTestDevices未使用・容量未計測。既存Simulator・DerivedData・実データを削除しない。依存追加・schema変更・commit／push／配布なし。
