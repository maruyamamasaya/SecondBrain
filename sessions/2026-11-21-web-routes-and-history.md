# Webの画面URLと履歴復元

- 既存SecondBrain Webの改善・本番反映依頼としてMATCH。Git root・CURRENT・関連実装・テスト・配布手順を確認。既存作業を保持。
- ホーム／AI一覧／人物プロフィール／本人プロフィール／参照資料／設定と配下へ個別のhash URLを割当。静的配信とCognito callbackを維持するため`index.html#/ai`形式を採用。CloudFrontや認証設定の変更なし。
- app.jsは画面表示、workspace-modes.jsはURL・履歴、workspace.jsはプロフィール・読み込み済み一覧を担当。画面移動でpushState、戻る／進むで復元し、復元操作自身は履歴を追加しない。
- 一覧のDOM・ページング位置・検索・タグ選択を保持。再読み込み相当では保存済み件数まで追加取得。非同期の連続移動に古い画面復元を適用しない。
- スクロール位置だけでなく基準投稿とviewport上の位置を記録し、遅延描画の高さ変動を複数フレームで補正。プロフィールの戻る操作は直前の画面へ、直接開いた履歴ならホームへ遷移。
- ログイン前の画面をsessionStorageへ一時保存し、callback処理後に復帰。既存の認証結果・PKCE検証を維持。
- Web54件成功。構文検査成功。本番Chromeでホーム→パッチ博士のプロフィール→戻るの同一投稿についてviewport上端544.7265625px／scrollY3773.75が前後一致。進む、プロフィールURL再読み込み、AI一覧への移動と戻るも成功。認証情報の取得・出力なし。
- 本番配布前退避：`/private/tmp/secondbrain-web-ui-before-20261121231715`、補正時`...231846`、文言調整時`...232112`。変更はapp.js・workspace.js・workspace-modes.js・index.html。
- 最終JS3ファイルはCloudFront配信一致、invalidation `IDC4SF0YGH562MNZ010VSTALUO` Completed。index.htmlの戻る文言を最後に追加配布しS3一致、invalidation `I1J38NWI1S97KRYM9MHEGMR9FI`。
- API／Worker／iPhoneの再配布なし。データ削除・初期化なし。iOS／XCTest実行なし、テスト端末作成0／削除0。XCTestDevicesは今回未使用（直前記録12KB）。
