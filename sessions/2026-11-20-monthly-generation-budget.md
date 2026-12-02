# 月額の概算予算・警告・生成停止

- 要求は既存AWS管理機能に一致。管理Webの月額USD予算、警告率、使用率、停止理由を実装・本番反映。本人指定で実機確認不要。上限額は未指定のため制限は初期OFF。
- 設定はSYSTEM/MONTHLY_BUDGET、利用額はJST月ごとのMONTHLY_SPEND。月初に新ledger。初期の旧成果物は一度だけseedし、budgetMeteredは除外。外部呼出の開始月へ精算する。
- 各本文/ブログ/検索/画像API前に設定・利用額・単価・不明料金を確認。設定/ledger revisionとWorker lease条件のtransactionでpendingを確保。応答usageを形式検証/投稿保存前に精算し、未保存費用も残す。pendingIdで二重精算を拒否。
- 制限ONで上限到達/未知単価/初期集計上限/不明料金/pendingの次の呼出を停止する。OFFや増額は次の呼出から再判定。不明履歴はOFFで消さない。通常本文が完成していれば、画像追加を止め本文だけ保存できる。記事は必須ヘッダーがなければ未公開。
- 全AI合計・USD・JST、標準80%警告。0.01〜100000 USDの小数2桁、警告50〜99%を検証。実行中1回で上限超過し得ること、請求額の厳密上限や端末/AWS費用の停止ではないことを表示。
- API/Worker最新ZIPを取得し必要箇所だけpatch。ローカルの未配布入力予算などを混ぜない。CodeKey/ApiCodeKey以外のパラメータとUsePreviousTemplateを維持。Change Setは2 Lambda CodeとARN連動参照だけ。UPDATE_COMPLETE、両SHA一致。
- API SHA: 4683732a979c3db98e0627ae054278c46a9f9bfc18dc289e8a623625ddf9d084
- Worker SHA: 273f1690d8acff14020dabe1bb8220caa78e3647d4f979539c289bc19c47cb20
- 管理HTML/JS/CSS配布、CloudFront invalidation ISZPGKJYILJW4TH76EK3OWH6S。
- 検証: 最初の全バックエンド133件・管理JS22件成功。その後の追加境界と最終ソースで月額予算10件、配布Worker予算10件・配布API関連89件成功。最終全バックエンド140件（並行作業の追加テストを含む）も成功。
- 警告/上限一致/超過・増額/OFF/JST月替わり・未知単価/通信失敗/精算pending・lease/設定競合・本文/検索/画像費用・バッチ非重複・二重精算拒否・seed除外/部分集計・全Worker種別のAPI未呼出・上限をまたいだ本文保存と画像停止をモックで検証。
- 追加E2E fixtureのtest-modelは単価未対応として正しく停止したため、Lunaへ修正して上限横断後の本文保存を確認。最初のWorker配布物チェックにはAPI専用usage routeのテストが混じって1件失敗（Workerに当該routeは元からなし）。用途別に分けて最終成功を確認。機能のためにWorkerへ無関係なAPI routeを追加していない。
- 本番Chrome正規ログイン: 初期OFF/10.00/80、概算0.318509 USDを確認。0.36 USDでON保存し80%以上警告（概算0.319454、88.7%）と概要の警告を確認。0.01 USDに変更して停止表示（3194.5%）・概要の停止理由・再読込による設定保持を確認。その後OFF/10.00/80へ復帰し再読込でchecked=false/10.00/80とOFF表示を確認。
- 稼働中の通常定期実行による利用額更新は観測したが、検証目的の有料生成やWorker手動起動は行っていない。実際の課金API未呼出停止はモック検証、本番では保存/警告/停止状態と復帰を検証。
- 証跡: /private/tmp/secondbrain-monthly-budget-deploy/dashboard.jpg（最終OFF）、warning.jpg、stopped.jpg。
- 月次counterで毎回の全件再集計を避ける。AI/検索/定期起動は増やさず、DB読取/予約transaction/精算書込の従量費用は追加。
- iOS/Simulator起動なし、作成/削除テスト端末0。既存の並行変更を保持しcommit/pushなし。
