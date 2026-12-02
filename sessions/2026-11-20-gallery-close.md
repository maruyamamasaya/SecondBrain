# 画像ビューアの閉じる操作修正

## 要求・調査

画像を開いた後に閉じられなくなるとの申告。SecondBrainの画像表示機能としてMATCH。Git rootとCURRENT／AGENTS／CODEMAP／TESTINGを確認。作業開始時から多数の既存変更があり、それらを保持。

ThoughtGalleryViewerの閉じるボタンは44pt frameがButtonの外側にあり、labelの操作範囲を拡張していなかった。端末での申告そのものの再現は未確認だが、押せる範囲に関する実装上の問題として修正。

## 変更

- Button label内に44×44ptとRectangleのcontentShapeを設定。
- 操作バーを上部safeAreaInsetに配置し、黒背景で画像の拡大操作と分離。
- VoiceOverのescapeで閉じる操作を追加。
- 既存UIテストをボタン両端での終了、再表示、ダブルタップ拡大後の終了へ拡張。
- ビルド時、CloudConnection.swiftのimport ThoughtCoreが解決不能。Coreファイルはapp targetへ直接含まれるため不要なimportを除去。

## 検証

指定Simulator iPhone 17e／iOS 26.5／EB3A49ED-6553-4D7E-B933-387951643EABのみ、並列無効・worker1・同時destination1でtestFourImagesOpenSelectedImageFullscreenAndCloseが成功（1件、失敗0）。最初は上記importでビルド失敗、修正後の再実行で成功。git diff --check成功。実機導入・実機での申告再現確認は未実施。

XCTestDevicesは前後ともUUIDフォルダなし、12KB。作成0・削除0。既存Simulator内のデータ初期化・アプリuninstall・DerivedData削除なし。

## 追加依頼：実機への反映

本人の依頼により、接続状態を確認したVespera（iPhone 17e、00008150-000C54280E33401C）を指定。既存署名・既存DerivedDataを使ったDebug実機build成功。devicectlのinstall appでcom.example.AiTextAppへ上書き成功し、起動引数なしの通常起動成功。アプリuninstall・データ初期化なし。実機の画像操作は今回未確認。Simulator／XCTestは再実行せず、テスト端末作成0・削除0、XCTestDevices残容量12KB。
