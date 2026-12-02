# 4分野の緊急情報とiPhoneのミオ管理確認

- Project Context: MATCH。Git root、AGENTS、CURRENT、CODEMAP、TESTING、OPERATIONSと実装を確認。既存の他作業の未コミット差分を保持。
- 所有者の本番PERSONAS／PERSONA_FOLLOWSとSYSTEM/PERSONA_COUNTを照合。登録26・有効26・フォロー26・正本26。「27件」は現状の実データと一致せず、取得時点で何を数えたかは不明。新たなアカウント削除・統合・役割設定変更は行わない。
- 日本民藝館の公式RSS、東京都美術館・東京都現代美術館の告知一覧、消費者庁のリコール一覧を緊急監視へ追加。4つともMacから公式実ページを取得・解析成功。東京国立近代美術館は403のため採用しない。
- 臨時休館・臨時休室・開催等の中止、リコール・使用中止等を対象。一般の開幕・販売告知・年末年始の定例休館は通常枠の対象で、緊急投稿を増やす目的ではない。
- リコールは食器・工芸生活道具等→小民藝、衣類・美容等→モード、その他→流行の順に1人へ振分け。同じ公表をこの3人が同時に拾わない。
- 日付のみのHTML告知は初回を基準として過去情報を新着化しない。次回以降の新しい内容／更新だけ検知時刻を持ち、発表日の精度と検知時刻を区別。失敗・構造不明・許可外hostを正常な空結果と扱わない。304で初見時刻を更新しない。
- 共通APIとミオに現在の登録／有効／フォロー数、人数正本との一致、登録AIの実名、取得時刻を明示。Web会話も生成前に最新状態を添付し、人数をLLMに数えさせない。通常ミオ投稿へも同じ数値・名前の指示を付与。
- 所有者app JWT専用GET /v1/app/mio/managementとPUT /v1/app/mio/checkを追加。Mio固定ID・有効状態を確認し、再確認以外のbodyや別操作を拒否。設定変更・削除・権限変更なし。
- iPhoneのミオ宛返信・生成依頼の準備時に、既存CloudConnectionから状態取得。「再確認して」等の直接依頼だけ非同期の確認依頼も行う。引用行・否定依頼からは再確認しない。取得失敗・未ログインは明示し、別AIへ状態を添付しない。依頼受付と完了、最新の人数取得時刻と10分監視記録の時刻は区別する。
- 検証: backend関連112件成功、最新本番から作ったAPI/Worker候補それぞれ43件成功。Swift関連12件成功、接続済みVespera（iPhone 17e）向けbuild成功。実OpenAI APIによる応答検証・確認用投稿／画像生成なし。
- 配布: UPDATE_COMPLETE、API/Workerの候補SHA一致、所有者app JWTのGET/PUT2ルートを実リソースで確認。本番データで登録／有効／フォロー26・人数正本との一致・iPhone用context 10,514文字を確認。
- 実機導入: 最初の上書き転送はIXRemoteErrorDomain 6 Connection interruptedで失敗。再接続確認後の再試行で上書き導入成功（com.example.AiTextApp）、通常起動も成功。
- 本番確認: 14:00:17 JSTに投稿や有料AIを行わないmonitor-checkを実行し、8人全員の公式監視接続・配信取得失敗0・緊急候補0・apiCalled=false・stale=falseを確認。新しい配信もAWSで取得成功。個人データはGit対象外の.local/persona-monitoring-extension-20261123配下のみ。
- Simulator/XCTestDevicesは使用・作成・削除なし。既存DerivedDataを再利用し、削除なし。XCTestDevices残量12KB。
