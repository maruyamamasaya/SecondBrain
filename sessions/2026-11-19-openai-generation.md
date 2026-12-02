# AI生成元のOpenAI統一

- 通常起動のAI生成をOpenAI Responses APIへ接続する。新規ペルソナ、旧設定の読み込み、旧JSONの取り込み、JSONの書き出しで生成元をOpenAIに統一した。
- 生成元の選択欄をOpenAIの表示に差し替えた。配布用ペルソナJSONのGemini指定41件も更新した。既存SQLiteのペルソナ設定はアプリの読み込み時に変換し、生成履歴・使用状況の実績値は保持する。
- Simulatorのビルドを妨げていたThought本文の未定義変数を、既存の全文データ参照に置き換えた。
- Coreテスト178件と指定iPhone 17e Simulator向けビルドが成功。テスト端末の新規作成・削除は各0台で、XCTestDevicesは12 KB。OpenAI APIへの実通信は未確認。
- Vespera（iPhone 17e）向けDebug署名ビルドに成功。既存アプリへの上書き後、起動後のプロセスと、既存SQLiteおよび内部バックアップ2世代の存在を確認した。
