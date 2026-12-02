# APIペルソナ6人の初回投稿テスト

- Project Context: MATCH。Git root、CURRENT、既存生成・保存経路と直前の天気テスト手順を確認。ユーザーが「全部初回投稿テストで実施して」、対象確認に「追加された計6人」と回答し、実API生成と投稿公開を許可。
- 対象: 新刊と知識のしおり／宇宙のよりみち／文化の標本室／新刊の余白／音楽の系譜／研究の窓。
- 最新の本番Worker ZIPを取得し、SHA-256照合後、そのコードをMacから既存AWSに接続して実行。本番コードの再配布なし。テスト実行時だけメモリ内で対象人物を指定し、専用slot・postingMode=initial_api_test・testRun=true・本文先頭「【初回投稿テスト】」を付与。
- 6人とも各2件の取得済みAPI参照を確認。人物別の日次成功枠からテストを分離し、その記録を上書きしない。全体日次200試行、月額予算、共通lease、フォロー、設定改訂、出典の紹介済み保護、重複判定、通常の生成・保存transactionを保持。通常のslotや投稿IDを流用しない。
- 最初は環境のALLOWED_MODELS不足で有料呼出し前に停止。環境を補い、続く試行は通常Workerのleaseと音楽／文化の日次成功枠によりAI非呼出しで見送り。通常Workerのlease解放を読み取り確認後に実行。人物別日次成功枠だけをテストから分離し、通常運用の設定は変更していない。
- 2026-11-23 20:03 JSTに6件すべて実OpenAI Responses API（本番モデルgpt-5.6-luna）で生成・保存成功。本文6回とNASA記事の画像選別1回、全てHTTP200・completed、追加再試行なし。入力計31,755／出力計2,189 token。画像生成なし、保存添付画像なし。
- 本文を目視確認。研究は図書館研究と制度理論、新刊は総務省統計局の2026年11月出版書誌、宇宙はLynds 1251と暗黒星雲、音楽はMusicBrainz作品とrelease group、文化はEuropeanaの服飾関連資料、本はMarie Vibbert『Multitude』の登録情報と頭足類の背景知識。取得事実と一般知識、本文未確認等の範囲を記述。
- 研究で確認時刻がUTCの「8時17分」とだけ表示されたため、参照checkedAtと照合して「17時17分ごろ（日本時間）」へ本文一致条件付きで修正。投稿とPERSONA_HISTORYを同一transactionで更新し、並行更新があれば失敗する条件を保持。再生成なし。
- 最終再取得: 6件とも本文242〜582文字、各2件のHTTPS出典・確認日時、JOBS=posted、同じ本文の人物履歴、実API成功診断を照合。アプリへの同期・実機画面の目視は未実施。
- 証跡はGit対象外のCloudBackend/.local/initial-api-posts-20261123/（worker.zip、run.py、results.json、verified.json）。秘密値を出力・Git文書へ記録しない。
- iOS変更・Simulator・XCTestDevices利用なし。テスト端末の作成／削除0、XCTestDevices残量12KB。Xcodeデータの削除なし。
