# Mac用ペルソナ管理アプリ

- macOS 13以降のSwiftUIドキュメントアプリ PersonaStudio を追加した。ローカルのThoughtCoreを共有し、ペルソナ一覧、作成、検索、編集、アイコンのJPEG埋め込み、資料参照、ニュースの関心分野、JSONの読み込み・保存を実装。
- UUIDと既存の設定を引き継ぎ、保存時にiPhoneのAIPersonaArchive検証を使う。ウインドウに「JSONを開く」「JSONを保存」ボタンを設けた。
- 編集後のJSON往復、UUIDとアイコンの保持、新規作成、不正@ID・重複@ID・詳細項目の拒否の5テストが成功。Releaseビルド・ローカル署名を完了し artifacts/PersonaStudio.app を更新した。
- 画面操作ツールのgetAppが長時間応答せず、画面の目視と実際のダイアログ操作は未確認。再試行を打ち切り、保存処理を直接検証した。
- iOS Simulatorテストは実行していない。テスト端末の作成・削除は0台。XCTestDevicesは12 KB。
