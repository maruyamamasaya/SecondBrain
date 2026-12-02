# Web投稿・AI会話とiPhoneでの閲覧

- 依頼：既存データを保持し、Web投稿・AI会話とiPhoneでの同じ内容の閲覧を設計・実装。途中の追加依頼で、上部のアプリ／管理タブに日常利用と運用設定を分離。
- 判定：MATCH。Git rootと現行文書・用語・設計判断を確認し、管理画面→API→Worker→DynamoDB、iPhoneの同期→SQLite→返信Relationと関連テストを調査。
- 設計：decisions/0024。旧POSTSと端末原本を保持し、新規共有テキストだけをWORKSPACE_*へ追加。UUID再送・入力fingerprint・条件付き末尾更新・commit順sequence・生成claimで重複や混在を抑止。APIにSecret読取を与えずWorkerを非同期起動。既存lease・月次予算と手動専用日次200試行を適用。
- Web：AIなし投稿／AI会話／継続送信、過去ページ、返信待ち・失敗・未確認、通信失敗後の元ID・相手・親を使った再確認。textContent描画。アプリ／管理タブ、管理の選択復元、左右キー切替。アプリで管理用サイドメニューを隠す。
- iPhone：CloudWorkspacePost、schema v31のcloud_workspace_posts、原文・投稿者・返信Relation・生成来歴の原子的取り込み。既存UUID衝突で原本を変更せず、soft deleteを復活させない。取得位置をSQLiteのMAX(sequence)から再構築し、DB復元・再起動後も保存済み地点から再開。既存クラウド自動投稿とは別API。最新schema v32の別作業の人物差分同期を保持し、syncCloudWorkspaceを独立した関数として組み込んだ。
- 検証：バックエンド全140件成功（当時の追加共有API6件を含む）。手動日次上限・再配信の検証追加後は関連8件成功。本番ベースの配布物でも共有API8件成功。Core回帰254件成功（既検証のRollingBackupTestsを除外）、最後のcursor変更後は関連7件成功。管理JSは最終29件成功。HTMLの構造・ID重複、JS構文、IaC lint成功。指定Simulator向け最終buildでBUILD SUCCEEDED確認。
- 回帰調整：並行するschema v32追加により、初回の広範Core実行で旧version期待値とダウングレードfixtureが失敗。現行versionと新規由来表・同期表のfixture除去を整合し、全体の再実行で成功。別作業の人物同期リファクタリングにより共有同期のインライン部分が消えたため、独立関数と呼出しにして統合し直し、最終buildを確認。既存ビルド先の競合を避けSwiftテストは専用の一時scratchを使用。
- ブラウザ模擬検証：localhost限定のMotoと外部AIモックで通常投稿→AI会話→継続送信、返信表示、狭幅の縦並び・横はみ出しなし、アプリ／管理切替を確認。ブラウザ表示倍率の影響で狭幅のDOM有効幅は487px。外部AIへの実送信なし。一時サーバーは停止済み。
- 本番配布：STS・CloudFormationのOutputsと現在パラメータを照合。未配布の別変更を混ぜないよう、本番API／WorkerのZIPにservice.pyの3か所とworkspace.pyだけを追加。IaCは本番templateへInvoke権限・API環境変数・app GETルートだけを追加した専用変更セット。置換／削除なし。定期実行とIntegrationの差分はLambda ARN等の動的な参照再評価で、スケジュール設定変更なし。UPDATE_COMPLETE、両Lambdaの配布SHA一致と更新成功を確認。
- 本番Web：直前の静的ファイルを控え、今回の機能とタブ分離だけをoverlayした5ファイルを配布。本番に未配布だった人物アイコン最適化は混ぜていない。CloudFront invalidationを発行し、正規所有者のChromeでアプリ／管理タブ、共有一覧0件の正常取得、AI45人＋AIなしの46選択肢、既存の管理状況を確認。両共有APIの未認証GETを拒否することも確認。アプリタブを開いて終了。
- 未確認：本番の実OpenAI返信生成、更新版の実機導入・通常同期。既存本番データにテスト投稿・会話を追加せず、設定・自動投稿スイッチ・キー・フォロー状態を変更しない。iPhoneから共有会話への送信、編集・削除同期、既存端末データの自動アップロードは対象外。
- 作成・削除したテスト端末は0／0。XCTestDevices残容量12KB。Simulatorテスト・データ初期化・実機上書き・DerivedDataの手動削除なし。
