# Web統計への統合

ユーザー依頼により投稿管理と実行・変更履歴の独立ページを削除。既存の費用・使用量ページを統計として統合し、投稿本文・実行履歴の羅列を件数表示へ変更。取得済み範囲のみの集計であることを明記。保存データとAPIを変更せず、旧URLは統計へ接続。

検証: JS構文、投稿・履歴・費用関連13件成功。統合後のナビ・旧URLも回帰確認。本番配布・画面確認は未実施。Simulator作成・削除0件、XCTestDevices操作なし。

## 本番配布・画面確認

- 依頼により本番反映。最新S3の4ファイルを退避し、統計差分のみ再構成。配布直前の競合照合で別作業の更新を2度検出し、その都度再構成して保持した。
- 配布候補の関連27件成功。未配布の別作業の学習ルートテスト1件は配布対象外として除外。
- index.html／app.js／workspace-modes.js／style.cssを配布。初回invalidation I886F3STCLVZN8W1AGM5CAU741、HTML互換修正 I7LPMPK6MCQ2IRL8YCSXRWPB9R。両方Completed、最終CDN配信4ファイルのSHAが候補と一致。
- 配布前から本番workspace.jsはcompose-dialog／compose-closeを要求する一方、HTMLは旧detailsのままで初期化停止。既存本文・formを保ち、HTMLをdialogに整合させて復旧。ローカルHTMLは別作業ですでに対応済み。
- 本番Chromeでメニューから独立2項目が消え、統計が表示されることを確認。投稿50件・画像付き5件・参照あり50件、実行50件（成功22／失敗3／見送り25／処理中0）、設定変更50件を表示。失敗絞り込み3件と解除50件を確認。旧投稿／履歴URLは統計を表示。横はみ出し0（通常viewport）。
- 設定保存・投稿送信・有料AI生成・Cost Explorer照会は実施しない。
- 退避と配布台帳: /private/tmp/secondbrain-statistics-release/。画面: production-statistics.jpg。
- Simulator作成0／削除0、XCTestDevices未使用。
