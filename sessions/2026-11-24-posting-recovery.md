# 取得失敗と有効AIの未投稿の復旧

## 調査範囲・事実

SecondBrainのAWS自動投稿としてMATCH。Git root、CURRENT、既存AGENTS／CODEMAP／TESTING／OPERATIONS、前回の資料取得調査、実装の入口→選択→予約→取得→生成→保存とテストを確認。大量の既存未コミット変更を保持。

2026-11-24 09:08 JST、本日62試行・35保存。全体は稼働しているが、ミオ報告・天気bot等を含む。追加した資料API10人のうち生命科学は08:19に通常投稿成功、e-Statは意図的休止。残りは未投稿、LoC以外の多くは資料2参照あり。前日からの投稿がある既存担当も、重複・根拠不足・同一資料で見送りが多い。

過去12時間のWorker完了ログは通常kind内でquiet_hours52、skipped34、報告等のcoordinationHandled=true posted16／duplicate_or_limit23、通常posted6等。2〜8時の夜間休止と優先処理があり、全投稿保存数を通常担当の稼働数と同一視しない。08:10の世界統計・08:45の生物・09:00の研究担当に想定される時刻枠は、緊急候補／毎時報告に置き換わり、時刻剰余方式ではその担当の順番が消えることをJOBS・ログ・現在の40人巡回で照合。同一緊急候補は30分後に繰り返し選ばれ、同じ話題として見送られていた。

## 取得経路

LoC検索APIへ正しいJSON要求を1回送ってもHTTP403（Cloudflare）。公式LC Labs https://data.labs.loc.gov/sanborn/ が公開するsample-data/metadata.json（約168KB、100件）をHTTP200で取得・形式確認。同じLoCの地図一次資料を使う公開経路であり、認証回避は行わない。固定の小容量JSONから8件ずつ巡回する。本文から画像未読・標本であることを伝え、新着と扱わない。NDLは取得件数を抑え単一要求の待ち時間を調整する。

## 変更と検証

service.pyへ通常カーソルの選択・予約・日次上限／休止時のadvanceを追加し、normal_rotation.pyを新設。persona_monitoring.pyで同一緊急hashを最大2試行へ。open_data.pyでLoCの取得／parseを修正、knowledge_discovery.pyでNDLを16件／20秒へ。5ファイルのみ。本番service.pyに未配布ローカル差分があるため、最新本番へ今回の置換箇所だけを統合し、他のAPI／Worker機能を混ぜない。

ローカル144件成功。候補Worker関連70件成功。候補API関連70件成功。巡回の判断はDecision 0038。追加定期起動・有料費用照会・IAM変更なし。e-Statは休止保持。

証跡はCloudBackend/.local/posting-recovery-20261124/（Git対象外）。本文・prompt・秘密値を監査出力へ残さない。iOS／Simulator不使用・XCTestDevices作成削除0。commit／pushなし。

## 第1反映と自然実行

正式Code変更セットposting-recovery-8d2e64740f1eを適用。UPDATE_COMPLETE・両Lambda Active／Successful・候補SHA一致。対象NDL／LoCのnextAttemptだけを旧値一致の条件付きで今回の確認時刻へ早め、kind=public-feedsの既存Workerを1回実行（AI非呼出し）。LoCは8件取得成功。NDLはAWSからHTTP429と原因を確定し、失敗時の次回予定を元の時刻へ戻した。Macからの成功だけでAWS復旧と扱わない。

09:24:23 JSTの自然枠job112で「YouTube・歌ってみた新着」がposted。同人物は今回の事前監査でhistoryCount=0／latestPostAtなし。NORMAL_ROTATIONの初回revision1・担当ID・同時刻と照合し、通常巡回が進んだことを確認。

## NDLの追加対処

公式OpenSearchのRSS書誌16件をMacからHTTP200で取得し、8件を既存の出版月・183日・URL検証へ正規化。pubDate（RSS更新日時）を出版日へ転用しない。SRUの複雑なCQLから公式OpenSearchへ切り替え、1要求16件／20秒・追加リトライなしを維持。SRU parserは過去fixture互換として保持する。

一時的な429／5xx／timeout等だけでは、通常資料の検証済みcacheが鮮度内ならstate=cachedとして参照を継続する。期限切れ・形式不正・休止は使わない。緊急候補はstate=okだけを使い、旧cacheを警報判定へ転用しない。Webへcache利用・appID待ちを日本語で表示し、再取得成功と混同しない。

追加ローカル44件・候補API72件／Worker72件成功。Web候補13件成功。最新本番React bundleをソースから完全再現できることを確認してから、日本語状態表示だけを統合。controllerは本番の旧互換版を維持し、未配布の検索／絞り込み等を混ぜない。追加変更セットsource-cache-recovery-e30ce4ae2761もUPDATE_COMPLETE・両Lambda SHA一致。

## 最終の実動結果

NDLの公式OpenSearchへ切替後、NDLだけの復旧確認を1回実施。09:26:55 JSTに本番Workerで8件取得成功・errorCode解除。LoCは09:19:19 JSTに8件成功。両担当の実設定と実cacheから、専用source IDの参照が各2件渡ることを再取得照合。

job112の投稿IDcf742f01-95a0-52c7-bc26-6fcf2ad5a387について、JOBS posted、POSTSの人物・ID・作成時刻、人物履歴の同一ID、80文字・出典1件を確認。自然な定期生成であり手動の架空テスト投稿ではない。新しい資料API担当全員の投稿完了を確認したとは扱わない。

Web2ファイルはS3候補一致・CloudFront Completed。新規取得成功／前回cache利用／appID待ちを区別する日本語表示を候補13テストで確認。API／Workerの両配布はUPDATE_COMPLETE・最終候補SHA一致。git diff --check成功。
