# 専属解説AIの引用投稿とWeb反映

- Project Context: MATCH。Git root、AGENTS、CURRENT、TERMINOLOGY、CODEMAP、TESTING、OPERATIONS、Decision 0036と関連実装を確認。多数の既存未コミット変更を保持。
- 要望：専属解説AI4人の引用投稿機能を実装しWebへ反映。
- 新規生成をparentId付き返信からquotedPostId／quotedPost付き独立投稿へ切替。本文には追加知識、別snapshotには引用元の投稿者・全文・日時・モデル・出典を保存。引用時点の内容と明示。旧返信は変更しない。既存の遅延・1成功/日・全体200試行・予算・フォロー・排他・改訂条件と成功markerを維持。引用への再反応を禁止。
- React投稿行と互換controllerの本文下に引用カードを追加。全文・出典を既存投稿詳細で開き、詳細内の引用元にも対応。文字列のHTML実行を避け、snapshot欠落／ID不一致は未記録表示。
- iPhoneは新規引用投稿を通常単独投稿として同期。iPhoneの引用カード／引用関係の保存は対象外。過去返信のrepliesToは変更しない。
- 検証：ローカル専用13件・Web41件成功。本番ZIPから構成したAPI／Worker候補は各51件成功、Web候補11件成功。候補の再ビルド前に旧bundleの再現SHA一致を確認。既存のHTML／bundle間のYouTube件数ラベル差分は検証用契約で従来値を保持し、別変更を配布しない。
- ブラウザ：架空データの実controller／HTMLで引用カード、全文・出典への遷移を確認。狭い幅でもpageWidthとviewport幅の一致を確認（指定390に対しブラウザ実測487px、390pxでの確認成功とは扱わない）。公開Webは正規ログイン状態で30投稿の取得と既存返信の表示保持を確認。確認用サーバーは終了。
- AWS：最新本番ZIPからknowledge_commentary.pyだけを変更した候補を作成。変更セットpersona-quote-bac8dc5e2d70適用、UPDATE_COMPLETE、両Lambda Active／Successful・候補SHA一致。自動承認レビューは最初、Role／Schedule／Integrationの変更表示を理由に拒否。現在と変更セットのテンプレート完全一致、変更パラメータがApiCodeKey／CodeKeyのみ、参照先がLambda Codeだけ、固定FunctionNameとReplacement=Falseを追加検査。権限・周期・API定義に実変更がない証拠を添えて再審査し、適用できた。
- 4人の保存済み指示は返信表現だけを引用投稿へ変更し、人物像・担当・文章方針を保持。revision／旧指示条件付きtransactionでarchiveと原子的更新し、全4人再取得一致。
- Web：最新本番ファイルへ今回の変更だけを統合し、views.js／workspace.js／app.js／style.cssをIf-Match配布。CloudFront Completed、公開4ファイルのSHA一致。認証・HTML・基盤変更なし。
- 生成確認：01:24 JST時点で専用設定enabled、文化／読書の当日日次成功枠は配布前返信で消費済み。音楽／研究は未消費。今回、実AIの確認用生成・テスト投稿・既存投稿の変換は行っていない。新規引用投稿の実本文と自然生成の完了は未確認。deployerのDynamoDB QueryはAccessDeniedのため、投稿一覧は正規Webで確認し、権限追加しない。
- 証跡・配布前退避・候補・テストログはGit対象外のCloudBackend/.local/persona-quote-20261124/。設定退避は600権限。設計判断はDecision 0037。
- Simulator／XCTestDevices作成0・削除0。iOSテスト／buildなし、XCTestDevices容量計測対象外。
