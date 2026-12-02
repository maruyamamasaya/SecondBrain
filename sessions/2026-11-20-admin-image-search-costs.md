# 本文・画像・Web検索の概算費用

- 要求は既存AWS管理機能に一致。AI別の本文/画像/検索/合計費用表と計算根拠を実装し本番反映。実機確認は本人指定で不要。
- 画像はFlareのテキスト入力/キャッシュ/画像入力/キャッシュ/画像出力（5/1.25/8/2/30 USD/100万トークン）、検索は既存モデルのトークン＋請求対象1000回10 USD。公式確認日2026-11-20。
- 根拠: https://developers.openai.com/api/docs/pricing 、https://developers.openai.com/api/docs/models/gpt-image-2.6-flare 、https://developers.openai.com/api/reference/resources/images/methods/generate 、https://developers.openai.com/api/reference/resources/responses/methods/retrieve 。
- 画像バッチusageは1回だけ計上し枚数を掛けない。旧記事はPOST_MEDIAの最初のusageを読む。旧モデル欠損は当時の固定Flareと推定した件数を表示。欠損/不正内訳は未計算、旧画像追加GetItemは合計100件の上限。過去データの書換えなし。
- 新規保存はimageGenerationにモデル/usage/count/size/qualityを同梱。検索usageにはAPI tool_usage.web_search.num_requestsとモデルを保持。出典数、web_search_callイベント数、max_tool_callsから料金回数を推定しない。旧回数欠損は未計算。
- APIとWorkerの最新版ZIPを個別に取得し、service.pyの検索記録・投稿/記事保存の3箇所、media.pyのバッチメタのみ変更。APIはさらにusage_dashboard.py/token_pricing.pyを更新。未配布の入力予算等の並行作業は混入せず、認証/IAMの範囲・Scheduler間隔・生成予算は保持。
- Change SetはAPI/WorkerのCodeと、それらのARNに依存するIntegration/ScheduleRole/各Schedulerの参照のみ。UsePreviousTemplate、CodeKey/ApiCodeKey以外のパラメータ保持。UPDATE_COMPLETE、両LambdaのSHAを配布物と照合。
- API SHA: 62147ddc8f7afaeb8f81bac367074f4db803827250b8e33e6552d130943cf044
- Worker SHA: 255ce59747e531b2bd69b077d6f49e85a6864d258f81dcde7afab7775bae3685
- 管理index.html/app.js配布。CloudFront invalidation I6EE94CU4EPWAROOSK44KE9V95、凡例の追記でI4FEORLC552LOI9SWLU1ZGBD23。
- 検証: バックエンド全124件、管理JS19件、JS構文とgit diff --check成功。配布Workerの関連72件、配布APIの最終集計11件成功。検索テストfixtureに完了状態/出典が不足した初回失敗は修正し、最終の全体テストでも成功。モックの一括3枚・混在キャッシュ・検索0/複数・不明回数・集計上限で非二重計上を検証。
- 本番Chrome正規ログインで、全体217生成・本文0.146689 USD（一部）/画像0.169225/検索対象記録なし/合計0.315914（一部）を確認。旧画像6バッチを計算。リラは本文0.008681（一部）＋画像0.078410＝合計0.087091（一部）。画像入力850・出力2472、3バッチで0.078410の計算一致を確認。今月/7日切替・人物絞り込み・根拠/単価と凡例表示も確認。実検索の正の課金回数の新規保存は本番で未実証（有料生成を検証用に起動していない）。
- 証跡: /private/tmp/secondbrain-media-cost-deploy/dashboard.jpg。
- 費用に関する質問へ、現在は保存済みusageから概算し、表示のためのOpenAI生成/料金API照会なしと説明。DynamoDBの読み書き/保存とLambda等の従量料金は別。個人規模では生成/画像/有料検索が主要変動費となる想定だが、実AWS内訳との比較測定は未実施。OpenAI費用管理APIの照会課金有無は公式の明示を未確認で無料と断定せず。Cost Explorerは1回0.01 USD・手動/キャッシュ維持。
- 調査CLIのDynamoDB Queryはデプロイロールに権限がなく拒否。権限拡張は行わず、正規ログインの管理APIで検証。
- iOS/Simulatorは起動せず、作成/削除テスト端末0。commit/pushなし。
