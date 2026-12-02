# 上部タブからホームへ戻る読書位置を保持

- 既存SecondBrain Web改善・本番反映としてMATCH。Git root・CURRENT・関連ルーター／描画／履歴テストを確認し、既存／並行変更を保持。
- 従来はタブからホームへ新規履歴を作るとscroll0を指定していた。最後のホーム状態を別に保持し、上部タブでの再訪時に投稿基準位置・スクロール・読み込み件数・検索条件を引き継ぐ。
- 履歴ごとの既存位置保存は維持し、ホーム以外のプロフィールのスクロールでホーム位置を上書きしない。ホーム状態をhistory.stateにも引き継ぐため、別画面再読み込み後のホーム再訪にも利用できる。
- 遅延描画の基準投稿をscrollIntoViewで表示してから位置補正する。既存DOM・読み込みバッファを保持し、タブ再訪時に先頭30件へ置換しない。

## 検証

- ローカルのルーター／ナビ8件と投稿位置復元1件成功。配布候補のルーター6件成功。構文検査・対象diff whitespace検査成功。並行追加の編集ガードのテストもローカルで成功。
- 本番Chromeで90件読み込み後、固定タブを座標で直接操作。AI→ホームで同じ投稿・90件・scrollY15435・投稿viewport上端-79.3359375pxが前後一致。戻るでAI、進むの描画完了後も同じ90件・位置へ復元。
- 初期の自動確認ではlocator.clickが固定タブのクリック前にページを中央へ動かす影響があり、550px程度違う状態を保存していた。直接クリックへ切り替えて実際の読書位置と比較した。投稿基準補正もあわせて安定化。

## 本番配布

- 最新本番から対象差分だけを組み込む。候補・退避：`/private/tmp/secondbrain-home-position-release`。他の未配布変更を含めない。
- workspace-modes.js SHA：`3420c71135b9742fdf6f70bae4315e0b445b28796068cd7d8c50ea6e6d5a658a`。invalidation `I6HN5GXC85S6XOHZ1OATVA6N5J` Completed。
- workspace.js SHA：`1d26c2d7532b4cc547109e09b997f010bd68329f09d69831546ed332572d9ccc`。invalidation `IAH15TNBSKRWERG7TTGQ0581NC` Completed。
- 両ファイルのCloudFront配信が候補と一致。
- API／Worker／iPhoneの変更・再配布なし。フォローや設定値の変更なし。Simulator／XCTestなし、テスト端末作成0／削除0。XCTestDevicesは未使用、直前記録12KB。
