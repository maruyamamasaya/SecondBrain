# AWSプロフィール保持と@ID別投稿領域

## 要求と境界

MATCH。Git root／CURRENT／用語／配置／検証／運用と既存コードを確認。本人はプロフィールをAWSで保持し、追加の本人確認なしで@IDを選択して、プロフィール・投稿も分けることを指定した。Decision0026のログイン利用者と活動主体の区別を参照し、既存Cognito単一所有者の接続内に限定して実装。複数の現実の利用者の登録や共有権限は未実装のまま。既存の多数の未コミット・並行変更を保持した。

## 変更

- `user_profiles.py`でプロフィール／@ID索引を保持。入力・改訂・一意性を検証し、画像を非公開S3へ保存する。最初のプロフィールは既存UUID／Web投稿領域を引き継ぐ。
- WORKSPACE_*の本文、会話、返信ジョブ、sequenceをプロフィールUUIDで分ける。WorkerイベントもUUIDを渡す。全体の生成lease・予算・手動会話日次枠は維持。不変UUIDによる選択で@IDの変更／旧ID再利用後の取り違えを防ぐ。
- iPhoneはプロフィール別Application Support、Caches、UserDefaults、SQLite、バックアップ・復元待ち領域を使用し、切替時にStoreと画面を作り直す。最初の所有者は従来の保存先を維持する。起動状態の変化を親画面へ伝播し、ホーム上部に選択中@IDを表示。隔離UI fixtureのプロフィール保存は本番へ通信しない。
- 写真送信は既存API body 210KBに合わせ128KB以下へ必要時縮小する。同時作業の関連調整を保持。画像原本を削除しない。
- Webに@IDの作成・選択・プロフィール保存を追加。本人の名前／画像／@IDをAWSから表示し、送信待ち・ブラウザ反応をUUID別保存。最初のプロフィールの既存記録は維持する。
- 端末内だけの全投稿や写真の新規AWSアップロード・双方向同期は追加しない。AI設定・公開自動投稿・フォローは共通。

## 本番配布・データ引継ぎ

- 最初の配布案は、本番とローカルに別機能の差分がある状態で一致検証を弱めた点を自動審査が拒否。拒否案を実行せず、本番ZIPの読み取りコピーから一意アンカーで最小パッチを作り直した。全未変更ファイルのバイト一致と変更hunkを確認し、固定artifactを直接テストした。
- 並行配布でWorkerのworkspace.pyにプロフィール呼出しが既に含まれ、user_profiles.pyが不足していたことも実物で確認した。既存の最新情報検索の変更を保持し、Workerでは画像API用依存を遅延読込にした。
- 実配布API11件・Worker13件のテスト成功。API側では未配布のWorker専用最新情報検索テストを対象外、Worker側ではAPI専用画像保存テストを対象外とし、各用途のコードを実物で検証。除外部分はローカル全体テスト／API専用テストと区別した。
- Change Set `user-profiles-verified-20261120220012`はAPI/Workerの固定artifactとiPhoneの4つのプロフィールJWTルートを更新。自動審査はScheduler等のModify表示も理由に一度実行を拒否。追加のread-only検証で該当6資源の本番／変更セット定義が完全一致、差分詳細もLambda/Role ARNのDynamic ResourceAttribute再評価だけと証明し、改めて承認された実行で反映。周期・権限・Targetの実変更やデータ資源の置換はない。
- UPDATE_COMPLETE、両LambdaのSuccessful／固定ZIP SHA一致、両プロフィールAPIの未認証401を確認。既存Webフォローを含む本番ソースを保持し、CodeKey／ApiCodeKeyを正式artifact参照へ更新した。
- VesperaのSQLite原本をread-onlyコピーし整合性を確認。実在の現在の名前・@ID・画像を、未登録の場合だけ最初の所有者へ条件付き登録。個人の名前・画像原本は非公開一時ファイルだけに保持しGitへ含めない。AWS用JPEGは512px・80,292bytes、S3再取得・SHA一致。元の440,148bytes画像は端末コピーで保持。
- Webは本番との差分が今回のUI・リクエスト分離だけであることを確認し、既存index.html／workspace.jsはETag一致を条件に更新、新しいuser-profiles.jsとともにS3再取得一致・CloudFront無効化を確認。

## 検証と限界

- ローカルbackend全169件成功後、プロフィールUUIDと@ID再利用の回帰を追加しプロフィール4件成功。Web全43件成功、最後の既存ブラウザ記録維持調整後の関連13件も成功。
- Coreの隔離SQLiteによる保存先分離／元DB再オープン1件成功。指定Simulator向けbuildとVespera向け最終build成功。中間版も含め上書き導入のみ、uninstall／初期化なし。配布ZIP生成、cfn-lint、git diff --check成功。
- 本番ChromeでAWS由来の名前・@IDとプロフィール欄を確認。同じ@IDを入力した選択で追加認証を挟まず再読込・既存投稿表示へ戻ることを確認。検証用の新しい本番アカウントや投稿は作らなかった。別@ID間の投稿・会話分離、返信保存とID再利用は隔離テストで確認。
- Vesperaの初回CLI起動要求はロックで拒否。その後、端末preferencesのプロフィール選択記録とSQLiteをread-only取得し、AWSと名前・@ID・JPEG一致、integrity_check=ok、既存523投稿すべての本文保持を確認。画面の全操作・別@ID作成／往復切替の実機目視は未実施。
- Simulator／XCTest端末の作成0件・削除0件。XCTestDevices残容量12KB。XCUITestは今回実行していない。
