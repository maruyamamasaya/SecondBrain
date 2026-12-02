# Webヘッダーとタブの固定

SecondBrain Webの既存UI改善としてMATCH。Git root、CURRENT、用語、CODEMAP、TESTING、既存の固定タブ記録と実装を確認。既存変更は保持。

タブはsticky指定済みだが製品名のヘッダーは通常配置だった。body直下のヘッダーを上端へ固定し、タブのtopへヘッダー実測高を設定。ResizeObserverで両者の高さ変更へ追従し、本文アンカーとホーム左右欄には合計高さと16pxの余白を適用。ログイン時の非表示ナビ指定・横スクロール・設定メニューを維持。

検証: Homebrew Nodeでnavigation／workspace_modes／iconsの既存18テスト成功、icons.js構文確認成功。標準nodeは--test非対応のためHomebrew版を使用。ブラウザ画面確認・本番配布は未実施。Simulator・XCTestは未使用、作成0／削除0。

## 本番反映・ブラウザ確認

本人の反映依頼で最新S3の2ファイルを退避し、CSS／icons.jsへ今回の差分だけ移植。本番変更なしを比較してから配布。アイコン再生成で失われないようembed_web_icons.pyの生成元も修正。関連18件・SVG3件成功。CloudFront更新I5P4IUMDRREO3IS618CZFFL89I、退避・候補・SHA台帳は/private/tmp/secondbrain-fixed-header/。

Chrome通常幅AIのscrollY3461.25／2097.5でheaderTop0、navTop71.992。390px幅AIでもheaderTop0、navTop67.988、設定・運用の開閉成功。通常幅ホームscrollY2728.75でheaderTop0、navTop71.992、左欄top150。実Chrome画面で固定表示と内容の重なりなしを確認。ブラウザのページ単独キャプチャはsticky描画が欠けたため、Chromeアプリの画面で目視確認。検索条件YouTubeとviewport overrideを復元。投稿送信・設定保存なし。
