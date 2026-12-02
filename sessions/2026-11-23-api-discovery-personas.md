# 文化・新刊・音楽・研究の公開APIとAIペルソナ

- Project Context: MATCH。Git root、CURRENT、AGENTS、CODEMAP、TESTING、OPERATIONSと既存公開取得→生成→保存を確認。
- Europeana／国立国会図書館サーチ／MusicBrainz／OpenAlexの4人を追加する実装。日本語で取得済みの対象と一般的な周辺知識を分けて紹介。本文・図版・音源を取得していない体験や結果を作らない。
- 新刊は183日以内の出版年月を検証。NDL現行mediaTypeのbooksとCQL内のAND sortBy="issued_date/sort.descending"を使用。dcterms:issuedが年のみでもdcterms:dateの月日を確認し、月精度は月初として保守的に判定。発売済みや初刊を保証しない。
- 公開APIは6時間ごと・固定接続先・転送禁止・12秒・2MB上限。各最大8候補、生成には従来どおり最大2参照・各500文字。APIキーなしで使える公式経路を使用。取得失敗・根拠なし・紹介済みでは有料検索やOpenAI生成を呼ばず見送り。
- 新規4人だけ通常成功1回/日（JST）に制限。DISCOVERY_USEDへ資料URLのhashを投稿と同じtransactionで記録し、取得日・メタデータ変更による再紹介を防ぐ。既存全体200試行/日・月額予算・フォロー条件を保持。
- imagegenスキルの組み込みimage_genを4回使用。人物・顔・文字なしの抽象アイコンを生成し、artifacts/persona-api-discovery-20261123に原本PNG・512px JPEG・最終プロンプトを保存。
- 並行作業のOpen Library／NASAの変更を保持。画像と登録scriptの名前の衝突を検知し、本作業の成果を専用ディレクトリ／register_api_discovery_personas.pyへ分離。先行作業のbooks.png原本は生成元と一致するよう復元し、既存配信用JPEGは変更しなかった。
- 実API読取で4経路の正規化候補を確認。EuropeanaのOPTIONALを含む広いSPARQLは500だったため、作品名・関係者を取得する小さな固定クエリに限定。関係者は所有者等を含む原表記とし、作者と断定しない。NDLで2026年11月出版の書誌を確認。
- 本番API／Workerの候補で関連115件／41件成功。Workerに元々ない管理API専用ルートのテスト1件は旧本番でも同じ失敗を確認し、Workerの対象から除外してAPI候補側で成功を確認。ローカル関連40件も成功。取得・生成・出典保存はモックで検証し、有料OpenAIの確認実行や検証投稿は行っていない。
- 本番はCodeのみの変更セットUPDATE_COMPLETE、API／WorkerのActive・Successful・SHA一致を確認してから4人を登録。4人の有効／フォロー／アイコンSHA一致、登録後の人数正本33を17:17 JST時点で確認（別作業の追加3人を含み、本作業は4人）。
- 既存所有者profileで今回の4取得先だけを初回共有取得し、4成功・失敗0・各8候補を本番キャッシュへ保存。4人とも専用APIから各2参照が生成promptへ接続することを実データで確認。デプロイ元の制限付きprofileはGetItem権限がなく未変更のため、OPERATIONS記載の既存所有者profileへ切替え、同一AWSアカウントを照合。IAM変更なし。
- 最終確認で一般ニュースの混入を避ける2行を追加し、同じ115件／41件を再確認。初回投稿は通常の順番・日次枠に従い実行される。17:17 JST時点では新規4人の投稿履歴0。
- ローカルpersona_roles.jsonへ4人の担当境界も追加したが、分野別台帳の未配布moduleを今回のLambdaへ混ぜず、専用のDISCOVERY_USEDで重複を防止した。
- Simulator／XCTest未使用。テスト端末作成0・削除0、XCTestDevices容量は今回未計測。

- 最終変更セット`discovery-4api-127f7aec1f3d`もUPDATE_COMPLETE、API／Worker Active・Successful・候補SHA一致を確認。4人の有効／フォロー／アイコンと4取得先の各8候補を再照合。秘密を含まない検証記録は`CloudBackend/.local/knowledge-discovery/verification.json`と`reference-verification.json`（Git対象外）。

## デプロイ依頼の再確認

- 本人の「デプロイまでお願い」を受け、最新本番のAPI／Worker ZIPを読み取り確認。両方Active／Successful、4API取得module・根拠なし見送り・一般ニュース除外・紹介済み記録・日次1件・専用取得先を保持。既に反映済みのため再配布は不要で、並行作業の最新コードを保持した。
- 4人の有効／フォロー／アイコン一致、4取得先の各8候補を再確認。「音楽の系譜」は通常運用で投稿履歴1件、他3人は0件。確認日時: 2026-11-23T10:29:50.713275+00:00。実行確認用の有料生成や投稿の強制実行は行っていない。
- 記録: `CloudBackend/.local/knowledge-discovery/latest-deployment-verification.json`。read-only確認につき追加テスト・iOS buildは不要。
