# 用語と表示名の統一

- 判定: MATCH。Git rootとoriginの登録名SecondBrainを確認。
- 依頼: 投稿を正式な機能名とし、用語表・画面・開発文書を統一。内部名称は維持。
- TERMINOLOGY.mdに製品／リポジトリ／project／Coreの対応と、投稿・AI・ナレッジ・参照資料・記憶・ブックマーク・振り返りの定義を記載。
- READMEを現行構成に更新。AGENTS、CURRENT、ARCHITECTURE、CODEMAP、TESTING、OPERATIONS、NEXT_FEATURES、QUALITY_BACKLOGに用語表を接続し説明中の旧呼称を整理。CloudBackend/READMEにも接続。過去sessions・decisionsは維持。
- iPhoneの表示・アクセシビリティラベル・エラー・Coreの表示名と、管理Webの「呟き」「ペルソナ」等を統一。UIテストの表示期待値を追従。
- Swift型・関数・path・DB・JSON rawValue・API・accessibilityIdentifier・AIプロンプトの識別用名称は維持。エラー分類は新しい投稿表記と従来のThought表記の両方を認識。
- 検証: 管理Webの既存JSテスト17件成功。Core categoriesProvideNextSteps 1件成功（実エラーと旧文言の分類も確認）。git diff --check成功。
- 指定Simulatorの存在を確認。最初のアプリbuildは、並行更新中の非同期メソッド呼出しでコンパイルエラー。その後呼出し側の並行更新を確認して再buildしたが、共有DerivedDataのbuild.dbロックで失敗。今回の最終アプリbuild成功確認・UI実画面確認は未完了。別のDerivedDataの作成や既存データ削除は行わない。
- インストール・本番配布なし。テスト端末の作成／削除0件。XCTestDevicesは前後とも12KB、UUIDフォルダなし。

## ビルド再確認

利用者の依頼で競合状況を再確認。実行中の同projectビルドは別のDerivedDataを使用しており、標準の既存DerivedDataで指定Simulator向けbuildを実行。終了コード0・BUILD SUCCEEDEDを確認。ログは`/tmp/secondbrain-terminology-build-recheck.log`。最終アプリbuild未確認を解消。実画面確認・インストール・本番配布は実施していない。テスト実行なし、新規テスト端末の作成／削除0、XCTestDevices残容量12KB。
