# Web操作修正の検証と本番反映

- Project Context MATCH。実装先行の修正を本人の明示依頼で配布する作業を開始。その後「全部解決まで継続、テストはWebのみ」と指示され、追加回帰・本番操作を実施した。iOS検証は対象外。
- Git root／CURRENT／既存調査・配布手順を確認。最新本番を退避し、未配布のキャッシュ／AIヘッダー等の別差分を一括配布せず、対象修正を組み込んだ。

## 実装と検証

- 最新／追加の再試行方式保持、プロフィール遅延応答とrevision保護、AI・プロフィールのbeforeunload、ブログ／レター詳細URL・履歴を反映。
- 対象フォームだけの待機制御、disabled状態の復帰・二重実行抑止、資料から開くAI編集のbody移動も反映。
- 本番で初回取得429時に再試行がない問題を追加検出。共通通知に再試行を追加し、失敗後も導線を残す。
- 並行する画面再設計でHTMLとJSが一時的に異なり、reader-profile-messageやcompose操作要素がない場合に初期化が停止。任意の操作要素を保護し、detailsとdialogの入力構成に対応。新しい資料フォルダ・統計統合・入力dialogなどの別作業は保持した。
- ローカルWeb回帰115件成功。本番候補の対象43件成功（読書／プロフィール／ルーター／DOM統合34、操作制御4、投稿再送・取得再試行5）。後続の本番app.jsの操作制御・初回再試行が候補と完全一致し、最終コードの統合・制御8件成功。
- 並行追加された未配布Learnleaf学習ルートのテスト1件は本番候補と意図的に異なるため候補でのみ除外。リポジトリのテストをskipへ変更していない。
- Webテスト中に並行追加されたmetadata回帰でfixtureのsetPersonas欠落を検出し、fixtureを修正して成功。新旧入力構成のDOM統合で見つけた任意操作要素の参照も修正した。

## 本番操作

- Chromeでブログ一覧→詳細URL→戻る→一覧→進む→同じ詳細、詳細URL再読み込み、一覧へ戻るを確認。
- AI編集がbody配下で表示されること、プロフィール編集の破棄確認をキャンセルして入力保持されることを確認。仮入力は戻して閉じ、保存・投稿作成・人物作成・フォロー変更はしていない。
- 最終の現行8画面は全件切り替え成功。CSS幅390pxでも8画面すべてscrollWidth390・横はみ出しなし。並行作業で10画面から8画面へ統合された変更は保持。
- 自動reloadやキー送信ではブラウザ標準beforeunload確認の表示を確定できなかった。ガードのpreventDefault・処理中判定はDOM統合で確認し、実手動／Safari条件をWEB-UI-10へ残した。アプリ内の破棄確認の取消は実画面で確認。
- ブラウザのJS確認がネイティブ操作後にツール上だけ残る事象は、確認状態を解除して継続した。未保存の仮入力は元へ戻して終了。
- 確認画像: `/private/tmp/secondbrain-operation-release/production-reading.jpg`。

## 配布

- 退避・候補・ログ: `/private/tmp/secondbrain-operation-release`。
- 配布対象はapp.js／user-profiles.js／workspace.js／reading.js／workspace-modes.js。HTML／CSS／API／Workerはこの作業で配布していない。後続の並行配布を検出し、最新を保持して対象修正が残ることを照合した。
- 初回invalidation: `I5NC7D5JJP0OGCNXGVHVSM9859`。初回取得再試行: `I7271SJ1W161MQOKY7TBZ7P2CW`。最終の互換修正: `I1WQKT8L3GPGG2VLB5CMPLYN7L` Completed。
- 最終の4ファイルは候補と完全一致。app.jsは後続の資料フォルダ更新があるが、操作制御・初回再試行の主要ブロックは候補と完全一致。全8対象の修正保持を確認。hashはverified-sha.json、機能照合はverified-features.json。
- 今回判明した問題は修正・本番反映済み。追加のブラウザ条件・実データ書込検証はQUALITY_BACKLOGのWEB-UI-08〜13の継続回帰へ記録。
- Simulator／XCTest未使用。テスト端末作成0／削除0。XCTestDevices容量未計測。
