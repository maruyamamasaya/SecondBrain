# ISS-013 ローカル同期信号の準備とAI自動生成の独立調査（2026-11-26）

## 実装したこと

`CloudBackend/scripts/notes_daemon.py` にopt-inの `run_observed` と `--status-path` を追加。指定しない既存実行は信号を書かない。状態は既存 `notes-state.json` と分離し、schemaVersion=1、固定statusと時刻4つだけを保存する。本文、ファイル名、認証値、例外message、件数は保存しない。正常結果は `unchanged`（AWS要求を省略）、`synced`（照合と必要な更新が成功。更新0件も含む）、例外は `failed`。処理中は `running`。時刻は `attemptStartedAt` / `attemptFinishedAt` / `lastLocalCheckSucceededAt` / `lastCloudReconcileSucceededAt`。成功時刻は処理完了時に採取し、失敗時は過去の成功時刻を保持する。`lastReconcile`を新しい成功時刻へ転記しない。

`signal_for_monitor`は呼出側の明示的な稼働期待とその開始時刻を必要とする。未稼働は `not_expected`、期待不明・旧schema・前セッション・不正時刻は `unknown`。記録の古さだけから失敗や期限超過を作らない。Mac停止・ログアウト・監視プロセスの終了を障害にしないため、期待の観測自体が途絶えた場合も `unknown` とする必要がある。現在の実装は期待の観測・通知・監視を起動しない。

## 残る境界

NotesSyncネイティブヘルパーの読み取り失敗・120秒終了、設定読み込み前の失敗、排他による実行省略、プロセス強制終了は今回のPython信号では確定できない。`running`の取り残しを自動で障害扱いしてはいけない。既存ヘルパーとLaunchAgentには未接続。Swiftソース・アプリbundle・plist・実設定・AWSに変更なし。状態信号の保存自体に失敗した場合も、中央側では記録欠落として `unknown` を維持する。実稼働を観測する前に、この範囲を統合する必要がある。

## AI生成が動かない件（同期とは別）

読み取りで確認した実装上の事実: `CloudBackend/infra/template.py` は通常生成5分、公開資料15分、ニュース6時間、ブログ9–23時、週次日曜20時のSchedulerを定義する。`service.py` のworkerはiPhoneから独立して動く。端末 `ThoughtStore.swift` はクラウドモード中の端末自動生成を抑止する。通常生成はenabled、深夜2–8時、月次予算、フォロー・有効人物、休止・資料・重複・実行枠等で見送られる。OpenAIキーはSecrets Managerから参照する実装。キー登録有無だけの既存summary信号があるが、今回本番の有無は取得していない。

既存 `operation_summary` は直近保存成功、JOBSの直近エラー・ジョブ、実行lease、理由を返す。ただし履歴は最大500件で、早期終了全件がJOBSに残る保証はない。`worker_observability.py` は開始・終了・state・例外分類を記録する。実ログは読んでいない。本番Schedulerの有効状態、最後の発火、直近成功/失敗/見送り、キー有無・現在設定・原因は未確認であり、IaCのENABLEDを本番稼働の証拠にしない。

最小案: 所有者向けの診断を「発火未確認」「発火して見送り」「生成失敗」「保存成功」「端末未取得」に分け、既存の時刻と固定stateだけで示す。判定材料が欠ければ未確認とする。Chat通知は生成停止の修復とは別の配信機能として、本人の送信先と本文/要約の指定を待つ。今回Chat経路・送信・課金API実行は追加しない。

## 検証と非実施

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s CloudBackend/tests -p 'test_notes*.py' -v` : 既存4＋追加4の計8件成功。新テストは一時フォルダ・固定データ・mock APIのみ。無変更時API省略、実際のrun分岐、例外時の成功時刻保持、機微値非保存、0600、旧schema・稼働期待・前セッションを確認。

生成observerを合成結果7種で確認し、stateの区別と本文非出力に成功。これは実生成や本番設定の検証ではない。AWS要求・資格情報・ログ本文・原本・iPhoneへのアクセス、Chat送信、監視起動、LaunchAgent変更、現行アプリ置換なし。iOSビルド・テストは対象外、テスト端末の作成/削除0台。XCTestDevices容量は対象外のため取得していない。


## 後続の実同期確認（2026-11-26 23:05 JST）

本人の明示指示でLearnleaf側のISS-013作業から本リポジトリの実同期を確認。対象は既存のMac資料同期でProject ContextはMATCH、Git rootを確認。登録済みLaunchAgentはNotesSync.appを900秒ごとに実行し、確認時runs=710、last exit code=0。既存bookmarkの専用ヘルパー手動実行も終了0（変更なし・AWS省略）。

続いて同じ同期lockを取得し、新しいsnapshot・既存Mac OAuth認証・通常のrun_observed→run→reconcileで実API照合。現用同期状態を一時フォルダへコピーしlastReconcileのみ0にして省略を避けた。削除待ち0を確認し、リモートのみの資料があれば書込み前に停止する条件を付けた。Mac87件・AWS87件、全87本文hash一致。GET3、PUT0、DELETE0、同期成功（更新0・参照解除0）。一時信号のsynced・成功時刻も確認。現用notes-state.jsonは実行前後のhash一致。原本・ヘルパー・設定・LaunchAgent変更0、AI呼出・Chat送信0。

この確認で実AWS照合は成功済みになった。変更発生時のPUT、再起動後の定期実行、ネイティブ失敗信号や恒久監視への接続は未実施。一時信号の成功をLaunchAgentの監視接続完了とは扱わない。実装変更なしのため単体・iOSテストの再実行なし。
