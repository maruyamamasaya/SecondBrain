# AIレター・AIブログのWeb対応

- Project Context: MATCH。Git root／CURRENT／TERMINOLOGY／CODEMAP／TESTING／OPERATIONS／Decision0018・0030と実装を確認。既存・並行変更を保持。
- 本人は既存iPhoneレターもWebへ同期する選択肢を指定。端末原本を保持して、通常クラウド同期から所有者共通のAWS受信箱へ複製する。関心サマリー・元投稿本文／IDは送信しない。
- `letters.py`でID原本と時系列一覧を同一transactionに保存。本文の異なる同一IDを拒否し、再送を冪等化。既読は未読へ戻さず、端末の同期応答にも返す。保存先・既存投稿・生成条件は変更しない。
- Webに`#/letters`・`#/blog`を追加。新規画面だけReact＋esbuildの静的bundleとし、既存認証・ルーター・S3＋CloudFrontを共用。20件／10件ページ、空・読み込み・失敗・同cursor再試行・本文の導線を用意。
- ブログHTMLは未接続templateで解析し、許可した文章要素だけへ変換。元のscript・属性・外部画像等は取り込まない。画像は認証付き取得・SHA-256照合。ログアウトでstateと遅延応答を破棄。
- 初回のブログ画像取得と共通初期取得が集中し、既存の全体エラー表示が出たため、閲覧画面を共通初期取得の完了後に開始。再読み込み後はコンソールエラーなし・正常表示を確認。

## 検証

- 最新Web関連94件成功（既存とReactの隔離DOM3件）。初期取得待ち・更新失敗後の先頭再試行・追加ページのcursor再試行・HTML無害化・既読・ログアウト後の遅延応答破棄を確認。
- 既存BackendTests69件＋新規レターAPI4件成功。本番API配布物を基準にした隔離候補でも新規4件成功。所有者／scope・入力検証・再送・不一致拒否・既読単調性・20件ページ境界・記事admin／app共用を確認。cfn-lint・JS構文確認成功。
- 指定Simulator向けbuild成功。Vespera（接続済みiPhone 17e）向けbuild・既存アプリへの上書き・通常起動成功。データ初期化・削除なし。通常同期後、本番Webに端末の既存レター1通を確認。
- 本番Chromeでブログ4件・全画像・記事本文、レター1通・本文を確認。架空レターを本番に作成せず、有料検証生成もしない。既存レターは既読だったため、未読→既読の実機往復は未実施。
- 架空データのローカル画面で記事／レター本文を確認し、狭幅でも本文の横はみ出しなし。viewport指定390pxに対し実測幅487pxだったため、厳密な390px検証とは扱わない。
- XCTest未実施。タスクでのテスト端末作成0／削除0、XCTestDevicesは12KB。DerivedData削除なし。

## 配布

- 退避・候補：`/private/tmp/secondbrain-reading-release`。最新本番API ZIPへserviceの3箇所とletters.pyだけを追加。Workerを保持。
- 変更セット`reading-20261122`はApiFunction／Integrationの更新とAppLetterPut追加のみ、置換なし。UPDATE_COMPLETEを確認。
- Webは最新本番を基準に対象5ファイルだけを配布。後続の並行作業によるAI編集ガード更新を検出し、その最新版app.jsとdialog-dismiss.jsの追加を保持して候補を照合。
- 原本のAIレター・既読・関心サマリーはSQLiteに残す。プロフィール別受信箱・Web側の独立生成・本文編集・削除は対象外。Decision0031に記録。
- 最終CDN配信の5ファイル（index.html／app.js／workspace-modes.js／style.css／reading.js）は候補とのバイト一致を確認。reading.js SHA-256: `cda3572cc1a6c2f8a3eb340b02cbda8477ef6a6be6df4b11488298cda9142f5e`。最終bundleの無害化変更後もReact3件成功。
- 最終画面のブログ一覧画像は`/private/tmp/secondbrain-reading-release/blog.jpg`。個人向けレター本文のスクリーンショットはリポジトリへ保存していない。
