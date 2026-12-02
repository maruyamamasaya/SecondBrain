# Web全体のLiving Auroraテーマ

## 対象と参照

- Git rootはSecondBrain。CloudBackend/adminの既存Webワークスペース／管理UIが対象なのでMATCH。ユーザー指定の参照リポジトリはGitHub connectorで読み取り、ローカル隣接リポジトリにはアクセスしない。既存の多数の未コミット変更を保持。
- https://github.com/maruyamamasaya/living-aurora-ui のPRODUCT、DESIGN_SYSTEM、themes/living-aurora、PROFILES、PORTING、tokens.css、semantic.css、Button／Card／GlassPanel／AuroraBackground、living-aurora.cssを確認。Reactの実装やギャラリーは移植しない。
- 読む・対話する・運用する長時間利用に合わせDashboard相当の低強度に翻訳。既存の静的HTML／JavaScript／単一CSSと配布経路を維持。依存追加なし。

## 実装

- `CloudBackend/admin/style.css`先頭にPrimitive／Semanticトークンを定義。背景05070C／080B12／0D1220、文字EEF2FF、Cyan55DDE0、Violet8B6CFF、Blue4C7DFF。補助文字AAB5CD／949DB3、主要CTAは可読性のためB7A5FF＋暗い文字。
- success／warning／error／favoriteを独立。既存スタイルの生色を役割別変数へ置換し、明るい画面の残留を防止。既存のレイアウトとメディアクエリを保持。
- 共通スケール：余白8／12／16／24／32、角丸10／18／28、操作160／220ms、パネル320ms。主要パネル・入力・モーダルへ対応。
- 情報面は不透明。上部stickyナビだけに低強度のガラス・上辺反射。背景は共有疑似要素の局所光で57秒のtransform／opacityのみ。カードごとの発光・浮上・背景ぼかしを追加しない。
- 共通ボタン、現在位置、hover、押下、focus、disabled、aria-busy、入力不正、状態色、フォロー、いいね、一覧、表、資料階層、コード表示、プロフィール、モーダル、通知、フッターを統一。モバイルの操作領域44pxを補強。
- モバイルは環境アニメーション／ナビblur停止。Reduced Motionは全環境アニメーション停止と静止構図維持、コントラスト強化／forced-colorsにも対応。

## 自動検証

- `/opt/homebrew/bin/node --test CloudBackend/tests/test_admin_*.cjs`：初回78件／最終81件成功（並行作業で追加された3件を含む）。認証、ナビ、履歴復元、投稿、プロフィール、資料、AI、予算、使用量等の既存境界。
- ブラウザでCSSOMに515ルールを解析できることを確認。静的HTML／CSS構成でpackage.json、lint／buildの対象はない。
- 不透明面6種（05070C／080B12／0D1220／12192A／182238／172637）上の色をsRGBで計算。本文最小13.72:1、補助7.45:1、muted5.65:1、Cyan9.35:1、状態色7.66:1以上。主要CTA9.44:1。入力境界は確認後697894へ引き上げ。

## ブラウザ確認

- localhostのみで一時表示用HTMLを生成。実index.htmlから外部スクリプトを外し、同じCSS、画面DOM、架空の表示データを利用。認証回避や本番API接続は行わない。一時HTMLは削除済み。
- 1280px／390pxでホーム、AI、参照資料、稼働状況、費用・使用量、投稿管理、実行・変更履歴、システム構成のdocument幅がviewportと一致。データ未投入画面は空状態での確認。
- ホーム、AI一覧、運用、システム構成、設定メニュー、モバイル設定モーダルを目視。モーダル幅352px／viewport390px。TabでAIタブにCyan2pxのoutlineを確認。
- スクリーンショット：`artifacts/web-living-aurora-20261122/desktop.jpg`／`mobile.jpg`。表示データは検証専用で製品には含まない。

## 未確認・配布

- 本番未配布。認証後の実データ、画像読み込み、全モーダルの内容別表示、実保存／送信、全状態の実通信再現、Safari／実機、OS設定を切り替えたReduced Motion／高コントラスト／forced-colorsは未確認。メディアクエリ定義は実装済み。
- iOS変更・ビルド・Simulator／XCTestは対象外。テスト端末の作成0／削除0、XCTestDevices未使用（容量未測定）。

## 後続の本番反映

2026-11-22、本人の追加依頼により本番反映と実データのデスクトップ／モバイル確認を実施。最新状態は`sessions/2026-11-22-web-living-aurora-production.md`を参照。上記の未配布・表示用データの記録は初回ローカル実装時点の履歴。
