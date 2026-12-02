# 品川・東京の毎時天気bot

- Project Context: MATCH。Git root／CURRENT／AGENTS／用語／CODEMAP／TESTING／OPERATIONSと既存の人物登録・Worker・予算・投稿保存を調査。他作業の変更を保持。
- 依頼: 気象庁APIで品川区・東京の天気／気温／湿度／降水確率、参考体感温度、服装案内を毎時投稿。OpenAI API利用、botレベルのジャンルと専用アイコン。
- 固定ID `384cbbc6-a94f-523e-881e-ff29d13e0335`、表示名「品川・東京 天気bot」、`accountRole=bot`、フォロー付きで1アカウント追加。登録正本は26→27人。bot役割は設定backupで保持。WebとiOSに「bot（定時情報）」分類／役割表示を追加。
- 東京地方（130010）の予報、東京・北の丸公園（44132）の観測を共通利用。品川区の実測としない。羽田は湿度の観測対象でないため4項目の共通地点に使わない。JSONに対して許可URL・転送拒否・1MB上限・12秒timeout、発表日時24時間・観測90分・未来／品質フラグ・欠測を検査。予報の対象時間を照合し、現在の降水確率がなければ次の対象時間を明記する。
- 体感温度はSteadman簡易式による参考推定（日射なし・観測風速をそのまま使用）。気象庁発表値と区別。気温／湿度／風速の欠測時は推定しない。
- OpenAI Responses APIは既存Secrets Manager・設定モデル・予算／usage診断を通じて服装の目安だけ生成。数値・URLを含む出力を拒否し、天気の本文・観測値・降水確率・対象時刻はコードで構築。取得／生成失敗は本番へ架空値を投稿しない。
- 既存5分WorkerでJST時間別のJOBSを原子的予約し毎時1試行。夜間も継続。botは通常巡回／日次ブログから除外。全体停止・フォロー解除・設定改訂・日次試行上限・予算停止・共通leaseを保持。失敗はその時間の失敗として記録し、次時間に再確認（有料自動retryなし）。毎時の時刻ぴったりではなく、その時間の最初の既存Worker起動で実行する。
- imagegenスキル・組み込みimage_genで天気ロボットの専用アイコンを生成。原本PNG・512px JPEG・生成プロンプトを`artifacts/persona-weather-20261123/`へ保存。S3原本との一致を確認。
- 検証: ローカル関連97件成功、最新本番からのAPI／Worker候補各28件成功、Web32件成功。追加のフォロー解除競合を含む天気bot9件成功。実気象庁から予報／気温／湿度／風速の取得と体感温度計算を確認。指定iPhone 17e Simulator向けbuild成功。XCTest／Simulator起動なし、テスト端末作成0・削除0、XCTestDevices残量12KB。DerivedData削除なし。
- 配布: 並行の別配布を検知し、その完了後の最新本番ZIPへ今回の最小差分だけを再適用。Codeのみの正式CloudFormation変更セットUPDATE_COMPLETE、API／Worker Active/Successful・SHA一致。IAM・Scheduler・保存schemaの変更なし。
- Webは最新app.jsの2箇所だけETag条件付きで反映。CloudFront Completed・公開SHA一致。新人物／フォロー／人数は共通transactionで登録。既存26人の設定上書きなし。
- 17:09 JSTの自然な定期実行で初回投稿保存を確認。気象庁17:00観測の気温11.1℃・湿度67%、18:00〜翌00:00の降水確率0%、参考体感6.7℃と服装案内を保存。実OpenAIは設定済みgpt-5.6-lunaで入力381／出力57 token、画像生成なし。登録・フォロー・アイコンS3原本・公開Web SHA一致も再確認。iOSのジャンル表示も指定Simulator／Vespera実機向けbuild成功後、接続確認したiPhone 17eへデータ消去なしで上書き導入。
- 秘密を含まない配布・検証記録: `.local/weather-bot-20261123/`（Git対象外）。
- Vesperaへの上書き導入は成功。通常起動要求は端末ロック（FBSOpenApplicationErrorDomain code 7）で拒否されたため、導入後の起動・アプリ内ジャンル選択・新アイコンの目視操作は未確認。端末データ初期化やロック解除操作は行っていない。
