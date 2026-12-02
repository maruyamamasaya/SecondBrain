# アカウント一覧選択と表示名・アイコン

- MATCH。既存の@ID入力による切り替えを、WebはプロフィールUUIDのselect、iPhoneは登録済みプロフィールのPickerへ変更。新規作成時だけ@ID入力を残す。一覧取得失敗時はiPhoneに理由を表示。
- ユーザー指定でサブアカウントの表示名をmasayaに変更。@IDと内部UUIDは保持。暖色の放射状モチーフをAppKitの単純図形で描画しJPEG化。公式ロゴ画像は使用していない。
- 本番Webの通常操作で対象へ切替後、表示名とアイコンをrevision付きPUTで保存。AWS成功メッセージ、再読込後のmasaya表示とアイコンimgを確認。元プロフィールを変更していない。
- Webのindex.html/user-profiles.js/masaya-avatar.jpgを配布。退避：/private/tmp/account-picker-web-232958。確認画像：/private/tmp/masaya-profile-confirmed.jpg。
- JS44件成功。追加テストは一覧の表示名/@ID、UUIDによる選択と失敗時保持を検証。
- 指定iPhone17e向けbuild成功。ログ：/private/tmp/account-picker-final-build.log。既存データ保持の上書き導入・起動を実施。実機Picker操作は未確認。
- Simulator／XCTest未使用、テスト端末作成・削除0件。
