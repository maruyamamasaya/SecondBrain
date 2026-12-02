# 創作画像・4枚ギャラリー・投稿文体の調整

## 要求と調査

画像生成付き投稿の復帰、最大4枚のX風配置と全画面表示、創作系ペルソナでの画像生成、ニュース系では文章または記事画像参照、長文・文学的投稿の増加。Git root、AGENTS、CURRENT、CODEMAP、TESTING、OPERATIONS、AWS設計判断を確認しMATCH。既存の大量の未コミット変更を保持。

原因は、画像生成が端末側のニュース自動投稿にだけ接続され、AWS投稿取り込みへは接続されていなかったこと。AWSのpromptと生成結果検証・CloudPost受信に140文字上限が残っていたこと。

## 変更

- schema v30でthought_additional_photosを追加。既存thought_photosの1枚目を維持し、2〜4枚目だけ追加保存する。生成画像の一括保存・人の写真付き投稿ともtransaction内で最大4枚。不正画像で全体rollback、再オープンと旧写真保持を検証。
- 投稿ComposerのPhotosPickerを最大4枚へ変更。選び直し・取り外し・失敗時の既存選択保持。
- 共通ギャラリーは1枚、左右2枚、大1枚＋右2枚、2×2の4枚。タップした画像からfullScreenCoverの黒背景viewerを開き、横送り、ピンチ／ダブルタップ拡大、閉じるに対応。AI生成と記事画像参照のラベルを区別する。
- AIPersonaCreativePolicyは役割・名前で創作／写真／絵／スケッチ／アトリエ／作曲などを対象にし、ニュース・公式窓口・報道・編集者を除外する。創作系は画像スイッチ未設定ならオン、既存の明示設定は保持。ペルソナ設定で1〜4枚を選択。低品質1024pxの既存モデルを維持し、予約済みの枚数（失敗も含む）を端末全体で24時間4枚までに制限する。
- AWS投稿同期後、新規取り込みの6時間以内の創作系投稿へ端末のKeychain OpenAIキーで画像を追加する。画像は本文保存後。AWSに画像生成を追加せず、端末の起動・同期とキーが必要。過去投稿の一括生成はしない。
- 公式ニュースHTMLのog:imageを追加取得する（既存HTMLを解析し、ページ取得回数は増やさない）。https://mrsgreenapple.comの同一hostのみ許可し、任意host・HTTPは除外。生成時snapshotのimageURLをCloudPost→ExternalBrainRetrievedChunkに任意項目として保存。画像は端末で参照表示し、取得不可ならテキスト投稿を保持。CDNなど許可外の画像は使わない。
- AWSの本文検証・受信をAI共通4000文字へ統一。Humanは140文字のまま。AWSの投稿形式はslot単位で25%短文／40%通常／35%長文（400〜1200文字目安）に振り分ける。長文時だけ出力上限4096 token、その他2048を維持。実際の長さを保証する分類ではなく生成指示。
- 読書・ことば・文学・スケッチ等は散文／詩／掌編／随筆を選べる指示にし、助言や問いの定型を避ける。ニュースでは創作の脚色を禁止。端末の話し方の抽選も25/40/35へ変更し、じっくりは350〜1200文字目安。

## 検証

- Core全213件成功。その後v29→v30の旧写真保持migration testを加え、画像関連4件成功（他Core実装変更なし）。
- バックエンド全60件成功、cfn-lint・git diff --check成功。
- 指定iPhone 17e Simulator、UDID EB3A49ED-6553-4D7E-B933-387951643EAB、並列なし・worker1で4枚グリッド→4枚目の全画面表示（4/4）→閉じるのUIテスト成功。画像と全画面viewerの添付を抽出し、2×2配置を目視確認。
- 最初のUI実行はfixtureの保存メソッド名を修正。その後、空のGroupに付けたtaskが開始されず画像が表示されなかったため、常設VStackにtaskを付けて修正。修正版で上記UI成功。
- Vespera向け最終build成功。AWS変更セットはすべてModify／Replacement=Falseで、本番へ適用しUPDATE_COMPLETE。
- OpenAI公式画像API referenceで現行モデル・n（複数枚生成）を照合。https://developers.openai.com/api/reference/resources/images/methods/generate

## 運用上の境界

画像生成は従来と同様に別途OpenAI課金。今回から枚数単位で24時間4枚に制限し、毎回4枚を生成する設定にはしない。長文を増やすため実際の生成トークン量は以前より増え得る。記事参照画像の取得失敗は本文投稿を失敗扱いにしない。自動投稿の日次200試行・AWSの既存取得頻度は維持する。


## 最終反映・確認

AWSはUPDATE_COMPLETEでWorkerのState Active／LastUpdateStatus Successful、CodeSha256がローカル配布ZIPと一致。Vesperaへ修正版を上書き・通常起動成功。導入前後を読み取り、schema v30・integrity_check ok・既存370投稿の本文/日時/削除状態保持・タグ関連245件を確認。元々写真0件で、直後にも実生成画像はまだ0件。新しい創作画像の実API完走と、変更後の長文投稿／記事画像の実配信は未確認。

本人から「画面確認は後でよい」の回答があったため、ミラーリングの使用中表示を確認した時点で実機画面操作は行わず終了。画面テストはSimulatorで完了しており、実機画面の確認のみ後日に残る。

XCTestDevicesは実行前後UUIDフォルダなし・12KB、新規作成0・削除0。既存Simulatorデータ初期化・DerivedData削除なし。UIテストは理由のある修正後の再試行のみ。最終git diff --check成功。
