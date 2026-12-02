# 用語統一の再点検

- 判定: MATCH。Git root確認、CURRENT・用語表・作業規約・検証方針を確認。
- 対象: iPhoneの表示／読み上げ／エラー、Coreの表示文言、管理Web、Mac旧互換ツール、主要開発文書、旧資料スターターの案内。
- 残件を修正: AI無効化ボタン、メンション読み上げ、ナレッジ下書き作成ボタン、AI設定の保存／読込エラー、SQLiteの3エラー、使用量のAI投稿表示、Macツールの4表示。
- 現行文書の参照資料／日次／登録の表記を統一。CODEMAPのiPhone設定編集という古い説明を閲覧専用へ訂正。PersonaStudioの旧iPhone取込手順は現行では利用できないと明記し、管理Web用JSONとは形式が異なる点を説明。
- MAC_VALIDATIONは過去のチェックリストと明示し、未チェックを現状の課題と誤認しないよう正本へ誘導。旧GitHubスターターも旧互換経路と明示。
- 維持: 内部型・ファイル・API・DB・通知キー・accessibilityIdentifier・プロンプト・検索キーワード・既定プロフィール・Mockサンプル・書き出し形式・過去sessions/decisions/・配布資料本文。TERMINOLOGYに検索時の例外を追記。
- ソースの静的検索によりiPhone／管理Web／Mac画面の旧呼称の修正を確認。実画面の目視確認は未実施。保存済み投稿・プロフィール・サーバー由来の本文は変更しない。
- Macツール: swift build --package-path PersonaStudio成功。
- 指定Simulator向けiPhone build: 終了コード0・BUILD SUCCEEDED。ログは`/tmp/secondbrain-terms-reaudit-build.log`。Macツールのログは`/tmp/secondbrain-terms-personastudio-build.log`。git diff --check成功。
- テストは実行せず、端末作成／削除0件。XCTestDevices残容量12KB。インストール・本番配布なし。
