# AI一覧の検索条件保持とWeb上部タブ

- 既存SecondBrainのWeb／iPhone改善・配布としてMATCH。Git root・CURRENT・用語・関連コード・検証・運用を確認し、既存／並行変更を保持。
- 検索語・ジャンル・フォロー中だけ表示を、WebはlocalStorage、iPhoneはAppStorageへ保存。端末間同期ではなく、同じブラウザ／端末で復元。一括解除操作を追加。無効な保存値は安全な初期値、消えたジャンルだけ解除。
- 追加指示で、共通メニューをサイドバーからmain先頭の上部タブへ移動。ホーム内の左プロフィール領域は維持。設定・運用はドロップダウン、他タブへの移動時に閉じる。

## Web検証・配布

- 関連8件（保存／復元・型／破損・保存不可・解除・ジャンル／名前／フォロー複合・画面切替／履歴・上部配置）成功。実配布候補にも同じ8件を実行し成功。
- 本番Chromeで「かな」＋VTuber＋フォロー中で1人、別画面経由・再読み込み後に3条件と件数保持、解除で62人を確認。上部横並び・設定サブメニュー・ホーム左領域保持を確認。
- 並行作業でキャッシュ・資料ツリー・フォロー反映等の変更が追加されたため、通常の全ファイル配布は新規未配布ファイル検出で配布前に停止。最新本番から今回の対象差分だけを候補へ組み込み、配布直前にも本番との競合なしを確認。
- 候補：`/private/tmp/secondbrain-filter-release/CloudBackend/admin`。退避：`/private/tmp/secondbrain-filter-release/deploy-before-20261121235712`。app.js／index.html／style.css／workspace-modes.jsを配布。invalidation `IAOP4ULIAA68S0IW5Y641CC0JL`。
- 共有作業ツリーの全JSテストは並行作業中の新規機能・fixture依存で失敗を含むため、全件成功とは扱わない。旧本番基準候補にも新規機能用テストは適用外。今回の検証は対象8件と本番ブラウザで実施。アイコンテストfixtureにブラウザwindowモックを追加。

## iPhone検証・配布

- Vespera（iPhone17e／00008150-000C54280E33401C）へ既存署名・DerivedDataで実機build成功、上書き導入・通常起動成功。ログ：`/tmp/secondbrain-filter-prefs-device-build.log`。
- ミラーリングで検索語（検証入力）・VTuber・フォロー中を設定後、terminate-existingによる通常再起動。再度AI一覧を開き3条件が保持されることを目視確認。一括解除で全62人へ復帰。フォロー状態や設定値は変更なし。
- データ初期化・uninstallなし。Simulator／XCTestなし、テスト端末作成0／削除0、XCTestDevices残12KB。
