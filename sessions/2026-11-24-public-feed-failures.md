# NDL・LOC・e-Statの取得失敗調査と分類修正

## 範囲・確認した事実

既存SecondBrainのAWS資料取得・ミオ監視としてMATCH。Git root、CURRENT、CODEMAP／TESTING／OPERATIONS、前回無料公開API導入記録と実装・呼出元・テストを確認。既存未コミット作業を保持。

既存所有者IAMでPUBLIC_FEEDSの3項目だけを読み取り、公式endpointを各1回確認。NDLは保存state=failed、最終成功2026-11-23 23:23:50 JST・8件、最終試行2026-11-24 05:23:50 JST。今回のMacからの直接取得・既存parserは8件成功。過去の失敗原因は例外情報未保存のため未確定。LoCは保存failed・成功なし、今回のmaps APIもHTTP403。e-Statはsource.disabled=true・appID待ち、保存済み取得レコードなし。取得処理は呼ばれていない。

ミオのfeedFailuresがstate!=okまたはstaleを全て集計しており、意図的なwaitingKeyも失敗へ混入していた。緊急監視未接続とは別の集計。

## 変更

public_feeds.py／persona_monitoring.pyの2ファイルだけ。意図的休止をfeedPausedへ理由付きで分離し、feedFailuresから除外。status読取時も既存MIO_MONITORの古い誤集計から現在のdisabledを除外する。取得失敗時にhttp_403／timeout／invalid_response／request_failed等の短いerrorCode・時刻を残し、snapshotと監視へ渡す。成功後に解除。応答本文・例外message・URL内の秘密値を保存しない。

取得周期・リトライ・HTTP上限・有効化設定・人物・AI指示・投稿・IAMは変更しない。LoCの制限回避はしない。NDLをサーバー復旧確認済みとは扱わない。

## 検証

ローカル関連41件成功。最新本番ZIPと対象2moduleの一致を確認して候補を作成し、候補moduleを先にimportしたAPI41件・Worker41件成功。新規テストは休止の分離・旧監視値の補正・短いコード・秘密値非出力・失敗cache保持・復旧時の診断解除。git diff --check成功。

退避・候補・公式公開応答はGit対象外CloudBackend/.local/feed-failures-20261124/。有料AI生成なし、費用照会なし、iOS／Simulator／XCTestDevices不使用・作成削除0。commit／pushなし。

## 本番反映・最終確認

正式Code変更セットfeed-failure-status-f28f385e2edbを実行。UPDATE_COMPLETE、API／WorkerともActive／Successful・候補SHA一致。最新本番に今回の2module以外の差分を混ぜない。

08:44:05 JST時点の本番監視記録を候補とSHA一致したstatusロジックで読み取り、失敗一覧はdiscovery-ndl／open-data-locのみ、e-StatはappID未登録の休止として確認。NDL／LOCの保存済み取得状態はfailedのままで、次回の診断はまだない。外部取得を強制したり、過去記録を書き換えて成功扱いにする処理は行わない。

公式資料も確認：NDL API仕様 https://ndlsearch.ndl.go.jp/file/help/api/specifications/ndlsearch_api_20250326.pdf 、LoC API利用上限 https://www.loc.gov/apis/json-and-yaml/working-within-limits/ 。HTTP403の原因を利用上限と断定する証拠はない。
