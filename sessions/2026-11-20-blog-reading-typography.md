# iPhoneの記事の文字と余白

- 要求はSecondBrainのiPhone表示に関するためMATCH。既存の変更を保持し、AIブログ表示だけを調整した。
- 保存済みHTMLは本文18px・h1がブラウザ既定の2em（約36px）。iPhoneの表示時にhead末尾へCSSを追加し、タイトル22px、本文16px、小見出し19px／17pxにした。
- 行間1.85、左右余白18px、段落・見出し・箇条書き・引用の間隔を設定。一覧タイトルはsubheadlineのsemiboldへ縮小。記事本文・保存データ・AWSは変更しない。
- 指定Simulator（EB3A49ED-6553-4D7E-B933-387951643EAB）向けxcodebuild build成功。git diff --check成功。表示のみの変更につきテスト実行なし。
- 実画面での長文・文字拡大・実機確認と配布は未実施。
- テスト端末の作成0、削除0。XCTestDevicesの残容量12KB。既存Simulatorデータの削除なし。
