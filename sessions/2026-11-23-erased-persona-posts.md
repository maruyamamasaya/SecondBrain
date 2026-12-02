# 削除済み42人の過去投稿をAWSから抹消

## 指示と対象

- 本人が「過去の投稿も抹消していい。データベースとかからも」と明示。直前に削除した42人の投稿と関連保存データを対象とするMATCH。Git root・CURRENT・AGENTS・既存整理記録・TESTING／OPERATIONSと保存経路を確認。
- 既存の68人／残存26人の設定退避から42 UUIDを確定。現在のPERSONASに42人が不在であることを各削除transactionで確認し、復元・保持対象の誤削除を防ぐ。
- 本番DynamoDBは所有者profileのConsistentRead Scanで投稿者ID・キー・画像参照だけを調査。本文は新たに取得・退避しない。個人データをGitへ含めない`.local/persona-post-erasure-20261123/`に操作対象メタデータと結果だけを保存。

## 削除結果

- 自動投稿350件、AIブログ5件、AIレター2件（正本と一覧の4行）を物理削除。
- DB削除は合計740行。内訳はPOSTS350、ARTICLES5、AI_LETTER2、AI_LETTERS2、PERSONA_HISTORY42、POST_MEDIA16、POST_VIEWS274、PERSONA_REST6、NEWS_USED7、WORKSPACE_JOBS1、GENERATION_PREFLIGHT35。
- 対象AIとの会話1件は本人の発言を残し、personaId=null／pending=falseとして削除済みAIとの紐付けだけを解除。対象AIが最終発言の会話や保持人物と共有する画像があれば計画段階で停止する。
- S3のmedia/{対象投稿UUID}/数値.jpgだけを選別。旧versionとDeleteMarkerも対象として16画像・16versionを削除。参照資料・プロフィール画像・別投稿の画像には触れない。
- 費用台帳・日次試行枠・請求診断・本文を含まない実行履歴は保持。削除で使用済み予算や試行回数を減らさない。投稿本文の復旧コピーは今回作成しない。

## 再取込防止

- 旧端末のAIレターPUTが、未登録の差出人UUIDでも新規保存できる経路を確認。本文を含まないERASED_PERSONASの42 UUIDを保存し、対象レターを拒否する。
- 先行チェックに加え、レター正本・一覧の同時保存transactionにも削除markerの不在条件を入れ、削除と再送の競合でも本文が復活しないようにした。
- 最新本番API ZIPからletters.pyだけを変更。CloudFormation変更セットはApiFunctionのCodeのみ・置換なし。Worker・Web・IAM・日次上限・月額予算は更新しない。

## 検証

- 削除対象・保持人物・本人の区別、プロフィール別の複製、共有画像・画像prefix・未解決の最終返信、消去markerによる再取込拒否と先行チェック後の競合rollbackを含む10テスト成功。git diff --check成功。
- 本番を再走査し、削除対象投稿／本文キャッシュ等の残存0、S3対象version残存0を確認。本人と残存AIの元レコード114件はメタデータ一致。残存AI26人・消去marker42件。保持側の新しい定期投稿が1件増え、残存POSTSは109件。
- DynamoDBのPointInTimeRecoveryはENABLEDのまま。新規の投稿・画像生成・OpenAI実API検証は行わない。
- Simulator／XCTest・iOS build・実機操作は未実施。テスト端末作成0／削除0、XCTestDevices容量は未計測。

## 抹消の範囲

稼働中のAWS DBと対象S3画像は抹消済み。iPhoneの既存SQLite、端末・外部バックアップ、DynamoDB時点復旧用バックアップの過去複製は消去していない。共有バックアップ全体の破棄や復旧機能の無効化は行わない。AWS側の削除だけでは既に端末へ取り込んだ投稿の物理削除は伝播しない。

配布完了の最終照合: CloudFormation UPDATE_COMPLETE、ApiFunction Active／Successful、配布候補とCodeSha256一致を確認。再取込防止を本番へ反映済み。
