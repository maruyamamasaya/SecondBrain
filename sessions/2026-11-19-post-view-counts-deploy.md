# 閲覧数のAWS本番反映・実機確認・追加費用

## 要求と境界

本人の明示依頼により、閲覧数対応をAWS本番と接続済みVesperaへ反映し、実カウントと追加料金を確認。Git root／CURRENT／前回作業記録／OPERATIONSを確認、Project ContextはMATCH。既存未コミット変更・本番設定・実機データを保持。

## 反映

- STSでsecondbrain-deployerの接続先が対象アカウントであることを照合。既存モデル・資料同期role・日次上限を維持してdeploy.pyのplanを作成。
- 変更セットはAPIルート追加と既存Lambda・依存するAPI integration／Scheduler関連のModify。削除・置換なしを確認し、作成済み変更セットをそのままexecuteした。管理Webは変更していないため再配置しなかった。
- 本番スタックUPDATE_COMPLETE。API／WorkerともActive・LastUpdateStatus Successful。両者のCodeSha256がローカル配布ZIPと一致。
- Vespera（iPhone 17e）の接続と識別子を確認。既存署名・DerivedDataで実機build成功。既存com.example.AiTextAppへ上書きし、通常起動成功。uninstall／DB初期化なし。
- 上書き前の実機DBを/tmpへ読み取り保存。schema28→29、既存341投稿の本文・created_at・updated_at・deleted_atがすべて一致し、タグ関連225件も保持。

## 実画面・データ確認

本人のロックと操作許可後、iPhoneミラーリングで確認した。

1. 一覧に目アイコン・累計を表示。対象投稿のメニューで「人の閲覧1回、AIの参照3回、学習への利用0回」を確認。
2. 同じ投稿の詳細閲覧後、人の閲覧が1→2へ増加。戻った一覧の合計も4→5となった。後続の別閲覧では人の閲覧3回。
3. 同投稿からKnowledge Draftへ移し、通常のOpenAI生成を1回実行。生成成功・プレビュー表示。DB上でlearningが0→1になった。確認用の未レビュー下書き「Summary」を1件保存（既存15件→16件）。正式登録・外部公開は行っていない。
4. ローカルAIの走査によりaiReferenceが記録されることをDBで確認。これは従来の候補収集の計測で、カウント専用のAI生成ではない。
5. 21:25前後の通常定期実行後、クラウド画面の通常同期で新規投稿1件を取得。thought_cloud_viewsは51投稿・累計10・最大1となり、10投稿への各1回のAWS参照を取り込めた。直前は50投稿・累計0。
6. 再び通常同期し、クラウド値が51投稿・累計10・最大1のままで二重加算されないことを確認。ローカルDBのintegrity_checkはok。
7. 実機のクラウド運用状況で自動投稿稼働中、日次108/200試行・94件保存を確認。料金表示は15:44取得の24時間キャッシュで$0.0000。当日新規料金の反映遅延があり、無料の証拠とは扱わない。

最後に端末が使われてミラーリングが終了した。再接続でも使用中表示のため、以降の画面操作は中止。計測・同期の検証は上記まで完了。確認用下書きは未レビューで残っている。

## 追加料金の見積もり

AWS公式の東京リージョン公開Price List（publicationDate 2026-11-11）を取得して照合。

- Standardオンデマンド書き込み：$0.715／100万WRU。
- Standardオンデマンド読み取り：$0.1425／100万RRU。
- カウンターは1KB以下、transactional writeは1投稿につき2WRU。最大200実行/日×10投稿×2WRU×30日＝120,000WRU、約$0.0858/月の追加書き込み。
- 閲覧数50投稿を1日100回同期する例では、強整合GetItemで50×100×30＝150,000RRU、約$0.021375/月の追加読み取り。初回の複数ページや追加投稿との合計が50件を超える場合は取得件数・API回数も増える。
- ほかにHTTP API・Lambda実行時間／リクエスト・小さな保存量／転送の増分がある。上記は追加費用のみで、既存生成のOpenAI代・既存AWS運用全体の費用は含めない。実際の同期頻度・実行時間で変わり、上限保証ではない。
- 人の閲覧は端末SQLiteのみ。表示ごとのAWS通信・新規Scheduler・カウント専用OpenAI呼び出しはない。検証用ナレッジ生成では通常のOpenAI呼び出し1回を使用。

出典:
- https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonDynamoDB/current/ap-northeast-1/index.json
- https://aws.amazon.com/dynamodb/pricing/
- https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Constraints.html
- https://aws.amazon.com/api-gateway/pricing/

## 権限・検証上の補足

デプロイ用roleおよび同一アカウントと照合した既存認証元でのDynamoDB QueryはIAM拒否。権限は増やさず、正規app認証の通常同期と端末DBの読み取りでエンドツーエンド確認した。DescribeStackResource単数もIAM拒否のため、許可済みListStackResourcesで反映済みリソースを照合した。実機DB読み出し1回は通信途中で切れたため、別の一時ファイルへ再取得してintegrity_check成功を確認。

前回Core208件・バックエンド56件成功からコード変更なし。今回実機buildと実画面・本番確認、git diff --check成功。Simulator／XCTestなし、新規テスト端末作成0・削除0、XCTestDevices残容量12KB。DerivedData削除なし。
