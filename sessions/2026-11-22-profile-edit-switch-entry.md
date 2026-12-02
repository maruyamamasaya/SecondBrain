# プロフィール編集・切り替え導線

- 判定: MATCH。SecondBrainの既存iPhoneプロフィール機能を改善。
- ホーム左上に本人アイコンの切り替えボタン、プロフィールに編集・切り替えの明示ボタンを追加。
- 既存の編集シートを編集／切り替えの2ページとして表示。切り替えはPickerと実行ボタンから、一覧の行タップへ変更。現在の@IDにチェックを表示し、取得失敗時の再試行を追加。
- 保存・UUID別保存先・切り替え時のStore再作成は既存処理を利用。既存作業差分を保持。
- 検証: 指定iPhone 17e Simulator UDID向けxcodebuild build成功、対象Swiftのgit diff --check成功。画面操作・AWS実保存は未確認。最初のsandbox内buildはSimulatorサービスへのアクセス制限があり、許可された実行で成功。
- XCTest未実行。テスト端末の作成0・削除0。XCTestDevices残容量12KB。Simulatorのデータ初期化・アプリ削除なし。
