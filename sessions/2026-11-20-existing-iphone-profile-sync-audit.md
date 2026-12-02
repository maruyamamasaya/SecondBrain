# 既存iPhoneユーザーの同期確認

- 依頼は既存プロフィールを最初の@アカウントへ引き継ぐ調査としてMATCH。
- 本番API配布zipをread-only取得し、user_profiles.pyと/v1/app/profiles routeが含まれないことを確認。現時点でiPhone人間プロフィール同期は本番提供されていない。Webは本人名・@youの固定表示。
- 作業ツリーにはユーザープロフィールAPI・iPhone syncUserProfile/saveUserProfile/selectUserProfile・プロフィール別保存先が追加されていた。未配布実装と現行本番を区別する。
- test_user_profiles.pyの3件成功。現物iPhoneの現在プロフィールと更新版導入状況は未確認。
- 複数の既存端末のどれを最初のプロフィールの原本とするかをユーザーへ確認中。端末の原本を確認せず仮名で登録しない。
- deployerのDynamoDB QueryはIAM拒否。別の認証情報へ切り替えず、本番Lambdaの配布物で同期API未配布を検証した。AWS書込・デプロイ・アプリ変更なし。

## iPhone 17eの原本確認

- ユーザー指定のVespera（iPhone 17e、00008150-000C54280E33401C）が接続中であることを確認。
- devicectl copy fromでLibrary/Application Support/ThoughtTimelineを`/private/tmp/secondbrain-17e-profile-source`へ読み取りコピー。SQLite quick_check=ok。
- 有効な人間Personaは1件：既存defaultHumanID、表示名maru、@myself。JPEGアイコン440,148 bytes。端末原本は変更なし。
- 作業ツリーのプロフィール送信処理を128KB以下・384px／quality0.65へ調整。API body上限210,000 bytesにbase64変換後も収めるため。端末原本への変換適用やクラウド登録は実施していない。
- 同じ作業ツリーのプロフィール実装が別処理で更新中で、最初の実機buildはbuild.dbロック。上書きせず再検証し、指定実機向けbuild成功（/private/tmp/secondbrain-profile-17e-final-build.log）。
- 未配布実装はプロフィール別のworkspace/Worker/端末保存先も含むため、APIだけを部分配布すると切替時のデータ分離を壊す。今回の確認だけではその一式の配布・実機上書きは行っていない。同期完了とは扱わない。
- SimulatorとXCTest使用なし、端末作成・削除0件。

## 同期完了の再確認

- 続行指示を受けCURRENTと後続のaws-user-profiles／second-user-profile作業記録を再確認。並行作業でAPI・Worker・Vesperaの配布と既存プロフィール登録が完了していたため、再登録や再配布はしない。
- AWS USER_PROFILESの既存defaultHumanIDをGetItemし、原本と同じ表示名・@ID、revision1、JPEG80,292bytesの保存を確認。
- ログイン済み本番Webを再読み込みし、AWS由来の本人名・@ID・アイコンが実際に表示されることをAXとスクリーンショットで確認。既存30件表示も維持。
- 後続配布の実機検証ではAWSプロフィール反映・JPEG一致・既存523投稿の本文保持が確認されている（sessions/2026-11-20-aws-user-profiles.md）。本確認で追加の投稿・設定保存・端末変更なし。
- 完了範囲はプロフィールの引き継ぎとWeb表示。全ローカル投稿・Web反応の端末間同期、複数ログイン利用者の共有権限は別の未実装事項。
