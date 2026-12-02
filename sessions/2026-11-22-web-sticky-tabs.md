# Web上部タブのスクロール固定

- 既存SecondBrain Webの改善・本番反映としてMATCH。Git root／CURRENT／関連CSS／ナビ検証・配布手順を確認。既存・並行変更を保持。
- style.css末尾で共通タブをposition:sticky／top:0、白背景・z-index20へ変更。ホーム左右の追従領域をtop88pxへ配置し、対象IDのscroll-marginも88pxへ設定。設定メニューのドロップダウンは既存構造を維持。
- 既存ナビ関連5件成功。本番ChromeでホームscrollY4392.5時にnavTop0・navBottom67.05・左領域top87.99、設定メニュー展開成功。途中のタブからAI一覧へ切替成功、AI一覧scrollY2086.25でもnavTop0。
- 最新本番CSSへ対象差分だけ追加して配布し、別作業の未配布変更を含めない。退避：`/private/tmp/secondbrain-sticky-tabs-20261122004947`。
- 配布SHA：`ab178b57e12dcd60d0f2598f84698fafd1aff42c3c3395b5af8846d34d19bcac`。CDN invalidation `IM91CQTUYP3OOVOPU9ECQZQM8`。
- iPhone／API／Workerの再配布なし。Simulator／XCTestなし、テスト端末作成0／削除0。XCTestDevicesは未使用、直前記録12KB。
