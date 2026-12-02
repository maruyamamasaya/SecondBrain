# 投稿の閲覧数

## 要求・判断

SecondBrainのThought／AI参照の既存機能に関連するためProject ContextはMATCH。既存の大量の未コミット変更を保持し、その作業ツリーを前提に追加した。

閲覧数＝人の閲覧＋AI参照＋学習利用。人は画面との交差がある一覧表示700ms／詳細表示で記録し、同一起動中の同じ投稿は30秒抑制。AIはAPI送信前の文脈収集・走査時に記録し、成功や公開を条件にしない。同一収集の投稿重複は1回。学習はナレッジ生成と確定記憶の再利用で、外部モデルの訓練の測定ではない。過去分は推定しない。

## 変更

- Core: ThoughtViewRepository、3種の内訳、合計、操作UUIDによる冪等記録。SQLite v29の2テーブルとhealth check。削除済み／存在しない投稿への加算を除外、既存回数保持。
- iOS: 一覧の目アイコン・内訳、表示と詳細移動の計測、AI返信文脈／過去発言／自動ニュースの話題履歴／要約対象／AIレター候補／ナレッジ生成・記憶再利用の計測。
- AWS: Workerの直近10投稿走査をPOST_VIEWSへ記録。所有者＋app scopeのGET /v1/app/post-viewsをIaC・OpenAPIに追加。
- 同期: 新規取り込み投稿と現在の一覧について最大50件ずつAWS累計取得。端末保存は最大値を取り、再同期・古い応答による二重加算・減少を防ぐ。旧APIは失敗しても投稿取り込みを継続する。
- CURRENT／ARCHITECTURE／CODEMAP／TESTING／CloudBackend README更新。

## 検証

- Swift Core全208テスト成功。v28移行、既存本文、再オープン、重複・同一操作再送、別操作加算、内訳、削除済み除外、AWS累計の最大値を確認。
- バックエンド全56テスト成功。生成失敗前の記録・同一slotの非再加算、不正UUID・scope・書き込み拒否を追加検証。
- 既存iPhone 17e／iOS 26.5／UDID EB3A49ED-6553-4D7E-B933-387951643EABを確認し、最終Simulator向けxcodebuild build成功。既存/tmp/secondbrain-reply-derivedを再利用。UI操作テストは未実施。
- CloudBackend/scripts/build.py、生成templateのcfn-lint、git diff --check成功。
- 最初のCore実行はsandboxのmodule cache権限で失敗し、/tmpのcache指定で解消。旧schema期待値を29へ更新。移行テストの日時はSQLiteの浮動小数精度差を避ける固定秒で検証。
- XCTestDevicesは新規作成0・削除0、前後12KB、UUIDフォルダなし。Simulator／既存データの初期化・DerivedData削除なし。

## 未実施・制約

AWS本番デプロイ・実機導入・実画面検証は未実施。端末の閲覧数のAWSアップロード・全端末合算は対象外。画面との交差は遮蔽や読了を保証しない。クラウド累計は通常同期で現在の一覧と新規投稿へ反映され、全保存済み投稿の一括再取得ではない。閲覧数を利用したランキング・注目度計算は追加していない。
