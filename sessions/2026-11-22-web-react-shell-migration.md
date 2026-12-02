# Web共通操作の段階的React移行

- Date: 2026-11-22
- Project Context: MATCH。SecondBrainの既存Webを、外観・機能とS3＋CloudFrontを維持して移行する依頼。

## 調査

Git rootを確認。CURRENT／AGENTS／TERMINOLOGY／ARCHITECTURE／CODEMAP／TESTING／OPERATIONSとDecision0030、admin/index.html、browser-ui.js、workspace-modes.js、既存Webテスト、web-readingの依存・ビルドを確認。AIブログ／AIレター・投稿入口・学習はReact導入済み。共通操作を第1段階とし、入力・保存・認証の所有境界を維持した。開始時から多数の未コミット差分があり、それらを保持した。

## 変更

- browser-ui.jsxを追加し、共通の投稿入口・アカウント表示・移動検索をReactへ移行。従来ID／CSSと既存node・listenerを保持。dialogはportal、既存nodeの移動は専用コンテナで管理し、observer／イベント解除を定義。
- ログアウト直後の残った操作も抑止。検索・候補を破棄し、再ログイン時に再構成。
- workspace-modesは共通UIが処理済みのクリックと修飾キーを再実行しない。
- 既存のReact／React DOM／esbuild・lockfileを再利用し、build:browser／build:all／test:browserを追加。生成browser-ui.jsは同じ静的配信対象。依存追加・API／認証／DB／配信インフラ変更なし。
- 外部接続・実保存なしのローカルfixtureと、所有境界・受入条件・後続段階のREADMEを追加。AGENTSの未移行記述を実装に合わせ、CURRENT／ARCHITECTURE／CODEMAP／TESTING／OPERATIONS／Decision0030に反映。

## 検証

- npm run build:browser成功（bundle約224KiB）。JS構文・git diff --checkを確認。
- 全Web回帰183件成功。実router・戻る履歴・移動取消・Ctrlリンク・未保存入力とnode／listener保持・検索／キーボード・認証終了後の操作抑止と候補消去を含む。
- ローカルfixtureの実ブラウザで検索→Enter→#/blog、戻る、既存投稿dialogの下書き保持、390px幅のアカウント表示を確認。documentWidth=viewport=390、ブラウザerrorログ0。CSSとHTMLのデザイン変更なし。
- 確認画像: /private/tmp/secondbrain-react-mobile.jpg、/private/tmp/secondbrain-react-commands.jpg。
- 本番配布・実認証・実API保存は未実施。投稿一覧・AI・資料・設定等は旧controllerが残る。詳細はREADMEの後続段階を参照。
- iOS検証は対象外。Simulator／XCTestDevicesの作成・削除各0件。容量調査なし。
