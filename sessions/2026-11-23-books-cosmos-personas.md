# 本と宇宙のAPIペルソナ

- Project Context: MATCH。Git root、AGENTS、CURRENT、用語、CODEMAP、TESTING、OPERATIONSと共有公開情報→生成→保存の実装を確認。既存未コミット差分を保持。
- 本「新刊と知識のしおり」とNASA「宇宙のよりみち」の2人を安定UUIDで登録。既存人物は上書きせず、同一transactionで人数とフォロー追加。S3アイコンの保存バイトを再取得照合。登録直後は26→28人、後続の並行登録による29人も確認したため最終総数を今回の変更だけの効果と扱わない。
- 本はOpen Library検索APIの直近3暦年・科学／心理／哲学／技術関連・日本語優先、英語も含め新しい初刊年順。著者・作品IDを確認できる候補だけ採用。初刊年を再版年や発売日と混同せず、本文を読んだふりを避ける。
- NASAは公式APOD Basic JSON。掲載日・撮影日・発見日を区別し、直近7日だけ参照。公開API情報とOpenAIが添える一般的な背景知識を分ける指示。APIキャッシュが失敗・期限切れ・空なら有料生成前に見送る。
- imagegenスキルの組み込みツールで人物なしの本／宇宙アイコンを別々に生成。紙の彫刻、深い青緑、アイボリー／琥珀色の光で統一。原本・配信用JPEG・最終プロンプトはartifacts/persona-knowledge-20261123/へ保存。
- 検証: 新規7件成功、共有公開取得11件成功、ローカルbackend76件成功。直前本番ベースのWorker候補93件は92成功・既存フォローrouteの1失敗（変更前ZIPでも同じ失敗を再現）。API候補の対象18件成功。実公開APIでは本8件・NASA7件を正規化できた。
- 配布: 最新本番ZIPから4ファイルだけ更新。変更セットの静的変更はAPI/WorkerのCodeのみ、他はARN依存再評価。UPDATE_COMPLETEと双方の候補SHA一致を確認。後続の並行配布でも最新本番のknowledge_apis.py一致、public_feeds.pyの分岐、service.pyの見送り、2配信定義の保持を再確認。
- 手動Lambda Invokeはdeployerに権限がなく拒否された。権限を追加せず、既存の取得・PutItem権限で2配信の初回キャッシュだけ条件付き投入。既存行があれば上書きしない。AWSで本8件・NASA7件、取得状態ok、2人の有効・フォロー・アイコンSHA一致を確認。通常の定期取得とOpenAI自動巡回を継続。実OpenAIの確認用生成・確認用投稿・自然投稿の品質確認は未実施。
- 並行作業が同じregister_knowledge_personas.pyを別の4人用に更新したため、そのファイルを保持し、今回の2人の登録定義をregister_books_cosmos_personas.pyへ分離。追加後の設定も照合済み。
- iOS変更・Simulator／XCTestDevices利用・作成／削除なし。Xcodeストレージの削除なし。
