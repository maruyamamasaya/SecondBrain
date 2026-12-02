# 管理Webの費用・使用量

- 要求は既存AWS管理機能に一致。人物別の生成成功数、投稿/記事・保存画像数、本文/検索の入力出力トークンを実装し本番反映。独立タブ、今月/7日/30日、人物絞り込みと再取得。
- 保存済みPOSTS/ARTICLESの必要項目だけを期間Query。各最大1000件、上限/最古日時を明示。失敗/見送り・保存中止・画像トークン・端末生成を含まない。欠損件数を表示。追加のAI/外部HTTP/費用照会なし。
- バックエンド117件、管理JS17件、JS構文、git diff --check成功。配布ZIPの使用量テスト4件も成功。
- 最新本番ZIPにrouteとusage_dashboard.pyのみ追加。Change SetはAPIのCodeと連動IntegrationUri参照のみ。UsePreviousTemplate/他パラメータを保持してUPDATE_COMPLETE、API SHA照合・Worker CodeKey保持を確認。管理3ファイル配布・CloudFront invalidation I64FLVXFOKV80EHTQB73UJ8SHU。
- 正規ログインの本番Chromeで全体45人、投稿211/記事2/生成成功213/本文538721トークン/画像6枚を確認。リラの絞り込みで生成11・本文34165・画像3・本文欠損1、3期間のJST開始日時、更新操作を確認。AWS費用の有料更新ボタンは押していない。
- 証跡: /private/tmp/secondbrain-usage-deploy/dashboard.jpg。実機確認は本人指定で不要、iOS/Simulator起動なし。テスト端末作成/削除0。commit/pushなし、並行作業を保持。
