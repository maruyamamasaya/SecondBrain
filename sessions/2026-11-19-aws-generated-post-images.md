# AWSで画像付き投稿を完結

## 要求・境界

本人が、画像生成もAWS側で行い、アプリを開かずに画像付き投稿を完成させたいと依頼。Git root／CURRENT／AGENTS／CODEMAP／TESTING／OPERATIONS／AWS設計と現行コードを確認してMATCH。既存の多数の未コミット変更を保持。前回の「本文はAWS、画像は端末同期後」という構成を置き換える。

## 変更

- CloudBackend/src/media.py: 創作系対象・ニュース／公式窓口除外、画像生成、24時間4枚の条件付き予約、JPEG/2MB境界、S3保存、部分失敗のcleanup。
- AWSに保存済みのSecrets Manager OpenAIキーを使い、既存モデルgpt-image-2.6-flare／low／1024px／1投稿1〜4枚。画像応答は90秒・12MBまで。失敗も予約枚数を消費し、自動再試行しない。
- Workerは本文生成後に画像生成→非公開S3 media/{投稿UUID}/{index}.jpg保存→投稿本文とPOST_MEDIAの原子的確定を行う。投稿metadataにimages（index/SHA-256）とimageStateを持たせ、画像生成失敗時は本文のみ保存。公開確定が競合した場合は保存した画像をcleanupする。
- Worker timeout 120→240秒、排他lease 180→300秒。検索・本文生成・画像生成の時間を確保し、タイムアウト前に別workerへleaseを奪われないようにする。Schedulerの頻度／200試行上限・非同期再試行なしを維持。
- 同じS3 bucket内のmedia/*だけにWorkerのPut/DeleteとAPIのGetを追加。資料documents/*への既存権限は維持し、画像の公開設定は追加しない。
- 所有者＋secondbrain/app scopeのGET /v1/app/post-images/{id}/{index}は、確定済みPOST_MEDIAのキーとSHA-256を照合してJPEGのbase64を返す。任意S3キー・範囲外index・改ざん・他scope・書き込みを拒否する。API応答はno-store。
- PUT /v1/app/personas/{id}/imagesでgenerateImages／imageCountをrevision付き更新。通常のペルソナ編集でも設定を保持。端末の設定変更は次の通常同期で反映し、既存の端末保存済み設定も一度だけ移行対象とする。
- CloudPostのimages／imageStateは任意項目で旧投稿互換。indexの連番・最大4枚・SHA形式を検証。
- iOSは本文の差分取り込み時に画像の取得待ちID/SHAをUserDefaultsへ保存し、認証済みAPIからダウンロードしてSHAと容量を再検証しSQLiteへ一括保存。失敗時は本文・同期cursorを戻さず、次の通常同期で画像だけ再取得する。アプリ終了後も取得待ちは保持される。
- AWS投稿から端末側の生成呼び出しを外し、二重課金・端末キー依存を解消。旧端末内モードの生成コードは互換のため残す。

## 検証と反映

- 変更前を含むCore全216件成功。その後追加したCloudPost画像metadataの検証を含むCloudPostTests3件成功（旧投稿互換・不正index/SHA拒否）。
- バックエンド全70件成功。アプリ同期なしの画像付き投稿確定・2枚設定（DynamoDB Decimal互換）・正規画像取得・改ざん/他scope/書き込み拒否・生成失敗時の本文保持・失敗分の予算消費・24時間上限/時計巻き戻り・重複slot非再生成・公開前の人物停止でS3 cleanup・revisionと通常編集での設定保持を検証。
- cfn-lint・Python compile・git diff --check成功。
- 実機buildは初回に既存DerivedDataのbuild.dbが別のビルドでロックされて失敗。プロセス・キャッシュを削除せず、同じ既存キャッシュで再試行しBUILD SUCCEEDED。
- STSで対象アカウント照合。Change Setは画像用API2つのAddと既存Lambda／限定runtime policy／依存リソースのModifyのみ、削除・置換なしを確認して適用。
- 本番UPDATE_COMPLETE、Worker Active／LastUpdateStatus Successful／timeout240。API／WorkerのCodeSha256がローカル配布ZIPと一致。
- 接続済みVesperaへ更新版を上書き導入成功。画面確認は先の本人希望を維持して行わず、今回CLIから通常起動も行っていない。実画像の本番OpenAI生成完走・実機でのダウンロード表示は、次の対象創作投稿と後日の画面確認で未確認。テストの画像APIはmockであり実生成成功の証拠とは区別する。
- Simulator／XCTestなし。テスト端末作成0・削除0、XCTestDevices残容量12KB。既存アプリのuninstall・データ初期化・DerivedData削除なし。

## 運用・費用

アプリを閉じていても、上限内の創作系投稿はAWSで本文と画像を完成させる。iPhoneは次回同期で完成済み画像を取得する。画像生成はOpenAI別課金のままで、AWS全体の24時間上限4枚で抑える。追加AWS費用は画像保存・取得・転送と画像生成中のLambda実行時間で、常駐サーバーや新規Schedulerは追加していない。画像生成失敗／予算上限時は文章だけの投稿となり、S3内の画像は既存投稿と同様に保持する。
