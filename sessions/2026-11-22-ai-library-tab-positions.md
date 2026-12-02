# AI一覧と参照資料のタブ再訪位置

- SecondBrain Webの既存ナビ改善・本番反映としてMATCH。Git root／CURRENT／ルーター／テスト／配布手順を確認。既存・並行変更を保持。
- `tabPositions`でホーム・AI一覧・参照資料の最後の位置を分離して保持。上部タブでの再訪に引き継ぎ、初回はscroll0。プロフィールはAI一覧と混同しない。
- 履歴ごとの位置は従来どおり`positions`へ保持し、ブラウザの戻る／進むは各エントリーの位置を使う。タブ位置mapをhistory.stateへ保存して中間画面の再読み込み後にも利用。既存homeフィールドは互換性のため維持。
- ホーム以外では隠れた投稿DOMのsnapshotを取得せず、他画面へホームの投稿基準位置補正を適用しない。

## 検証

- ローカルのルーター／ナビ10件成功。最新本番を基準に作成した配布候補の対象8件成功、構文検査成功。
- 本番ChromeでAI一覧62人の途中（scrollY1528.75、表示中AIの一致）→参照資料→AI一覧で位置一致。参照資料82件の途中（scrollY4291.25、31行目のviewport上端549.12109375）→AI一覧→参照資料で両値一致。ブラウザ戻るでもAIの1528.75へ復元。
- 確認は固定タブの座標を取得した直接クリックで実施。資料の見出しをクリックして位置を合わせ、設定・資料本文・フォロー状態は変更していない。

## 配布

- 候補・退避：`/private/tmp/secondbrain-tab-position-release`。最新本番workspace-modes.jsへ対象差分だけを組み込み、別作業の未配布テーマ等を含めない。
- SHA：`7ad70fc47d8984ea3727d44ea5601b24ee1ce469e5c15539855031a4cc37cfff`。CDN invalidation `I8RHITEKL1HH2X8X8HRO1MJ7TU`。
- iPhone／API／Workerの変更・再配布なし。Simulator／XCTestなし、テスト端末作成0／削除0。XCTestDevices未使用、直前記録12KB。
