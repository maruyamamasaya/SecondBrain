# Webプロフィール機能の本番反映

## 本番反映

- 判定MATCH。本人の明示依頼でWebへの配布とブラウザ確認を実施。Git root・CURRENT・OPERATIONS・既存の配布記録を確認。
- 本番退避・候補: `/private/tmp/secondbrain-profile-release`。最新のHTML／workspace.jsに今回のプロフィール差分だけを組み込み、user-profiles.jsを更新。API／Worker／iPhoneは配布しない。
- 配布直前にstyle.cssの並行更新を検出して停止。最新本番にはテーマと本人画面用CSSが配布されていたため保持し、CSSは書き込まない。自動レビューで指摘されたCSSへの誤MIME指定の可能性は、CSSを配布対象から除いて解消。
- 配布: index.html、user-profiles.js、workspace.jsの3ファイル。no-storeと各正規Content-Typeを指定。
- CloudFront invalidation `I8JXEZKG5702VOH6L6U9BKRV6R` Completed、CDN3ファイルのSHA一致。SHA一覧は退避先release.jsonへ保存。
- ローカルWeb全83件成功。配布候補の関連32件成功。未配布のフォローチェック／キャッシュ向け3件は変更前の本番でも同じ失敗であり、対象変更とは区別して候補テストのみskip。リポジトリのテストは変更しない。

## ブラウザ確認

- Chromeの専用タブで既存認証を利用し本番を確認。
- ホームの編集画面に既存表示名・@IDが表示。仮入力を保存せず閉じて再表示すると元に戻る。
- 切り替え画面に2件表示、選択中は操作不可。他方へ切り替え→選択中表示を確認→元のプロフィールへ復帰。
- 本人プロフィールから編集／切り替えの両画面を開き、Escおよび閉じるで復帰。
- 確認画像: 退避先profile-switch-production.jpg。ユーザー名や@ID・投稿本文は作業文書へ転記しない。
- プロフィールの保存・新規作成・投稿・フォロー操作は未実施。元の選択へ戻して終了。
- Simulator／XCTest未使用。テスト端末の作成0／削除0。XCTestDevicesの直前記録12KB。
