# iPhoneホーム上部の余白

- MATCH。上部が詰まるとの依頼を受け、ホームのprincipal toolbar内の2段表示を調査。
- ナビゲーションバーは標準の単行タイトルへ戻し、選択アカウントの画像・名前・@IDをスクロール本文先頭の独立した行へ移動。上16pt／下18pt、行内3ptの余白を確保。safe areaは維持。
- 指定iPhone17e向けbuildで検証。実画面の自動確認はComputer Useが利用不可のため未実施。変更は表示配置のみでデータ・同期・認証変更なし。
- Simulator／XCTest未使用、テスト端末作成・削除0。

- 実機build成功。iPhone17eへ既存データ保持で上書き導入・通常起動成功。ログ：/private/tmp/iphone-top-spacing-build.log。
