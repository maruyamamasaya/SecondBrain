# 実機不要のP1対応: CORE-04／API-01

ユーザー依頼: 実機確認は後日まとめ、実機を使わずに進められる高優先度課題から対応する。Git root・CURRENT・課題表・CODEMAP・TESTING・入口→repository→Provider→既存テストを確認しMATCH。多数の既存・並行変更を保持。

## CORE-04

AIPersonaRepositoryに人物×期間の保存済みニュース件数取得を追加。SQLiteの既存出典台帳とindexを使いschemaは変更しない。端末の状態読込では保存件数を復元し、件数が読めない場合は生成しない。saveGeneratedNewsでもBEGIN IMMEDIATE内で端末Calendarの1日20件未満を確認し、出典と本文を一緒に保存。Memory repositoryにも同じ仕様を反映。UserDefaultsはリトライ時刻・失敗回数を保持する。現在通常運用では端末の旧ニュース生成自体が停止しており、AWSの全体200試行枠は変更しない。

新規テストでDB再オープン、別接続の古い件数、UserDefaultsなしでの件数復元、失敗rollback、削除後の枠保持、人物別独立、翌日・開始inclusive／終了exclusiveを確認。

## API-01

用途別64,000／128,000文字とUTF-8の共通予算をCoreで定義。Provider／直接クライアント／Usage経路で通信前に検査。画像生成も組み立てたpromptを検査する。超過時は原文を変えず日本語エラー、保存callbackを呼ばない。Usageのローカル中止を別分類としtoken値を作らない。送信前画面は文字使用量と上限を表示。AWSはrequest_openaiの128,000文字／JSON512,000 bytes検査をSecrets Managerより前に追加した。設計と情報境界はdecisions/0021-ai-input-budgets.md。

## 検証・未実施

- Swift全233件成功、最終関連14件成功。隔離した一時SQLiteとモックだけを使用。
- Pythonバックエンド全113件成功。新規入力予算3件は秘密値取得・urlopen未呼出しも確認。
- 指定既存Simulator向けbuildと、最終画像ガードを含む差分buildの双方が成功。
- 実機導入・起動・UIテスト・実外部AI送信・AWS本番反映は行わない。表示と通常操作は課題表IOS-QA-03へ登録。
- Xcodeテスト端末の新規作成／削除は0。開始・終了時ともXCTestDevicesは12KB、フォルダ一覧の差分なし。

次の対応は未対応コード課題から選び、実機待ち項目を完了扱いにしない。PERF-06/08の背景化・backup集約の既存作業を巻き戻していない。
