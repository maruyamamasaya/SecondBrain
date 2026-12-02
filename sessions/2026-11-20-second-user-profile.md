# 2つ目の所有者プロフィール作成

ユーザーの依頼で、同一所有者の2つ目のプロフィールを作成。@ID・表示名は任せるとの指定を受け、作成値はユーザーへ返答する。プロフィールの個人情報・識別子・画像・tokenは本記録へ記載しない。

## 実施

既存の本番プロフィール作成・iPhone切替導線を確認。直接SDK経由の準備は既存deployerのQuery権限不足で作成前に停止した。権限は拡張せず、ログイン済み管理Webの通常UIから作成した。元のプロフィールは編集保存していない。作成後に新プロフィール表示と、元プロフィールへの再切替・既存の会話表示を確認。Webは元の選択へ戻した。追加AI生成や投稿はしていない。

同一所有者の活動主体の追加で、Cognitoログイン利用者や共有権限の追加ではない。本人の投稿・会話・端末SQLiteはプロフィール別、AI設定・フォロー・予算・公開自動投稿は共通という既存仕様を維持。

## 検証

backendのtest_user_profiles.py 4件、CoreのUserProfileStorageTests 1件成功。ログは/private/tmp/secondbrain-second-profile-backend.logと/private/tmp/secondbrain-second-profile-storage.log。Webの作成・切替を実操作確認し、DynamoDB GetItemで元と追加のプロフィールを再取得する。iPhoneの既存プロフィール編集画面には@ID入力による切替導線があり、今回コード変更・再配布は不要。

実機での往復操作・投稿分離・再起動後の選択維持は課題表に残す。Simulator／Xcodeビルド・実機操作は今回未実施。
