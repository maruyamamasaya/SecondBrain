# AI生成準備・生成済み投稿と返信の保存負荷改善

- Project Context: MATCH。既存未コミット変更を維持。作業中に並行反映された記憶の関連検索・asOfによる選択、背景publish、UI分割等も保持。
- 通常AI投稿・手動／メンション自動返信の会話、過去の発言、過去の会話、記憶の取得／選択とprompt構築を背景へ移動。LocalKnowledgeLibrary.contextはMainActor上で索引・許可範囲・準備状態をsnapshotし、検索自体はdetached taskで実行。
- 参照／学習回数と資料参照履歴のSQLite書込を背景化し、件数は一括反映・古い件数で減らさない。取消・人物設定変更後の準備結果を要求IDで破棄。
- 手動生成を明示的な背景呼出しにし、親の取消を生成Taskへ伝播。手動返信は既存の背景publish・二重保存抑止・下書き保持を維持。生成待ちの取消後は古い結果／エラーを反映しない。
- CoreにAIPostDraftとGenerateAIPost.generateDraft／publishを追加。通常投稿の生成結果を保持して、DB保存失敗時は同じ本文・ID・provider/model・出典snapshotの保存だけ再試行。UIに生成済み本文と保存再試行を表示し、保存待ちの画面終了・再入を抑止。メモリ上の一時保持であり強制終了後の復元は未実装。
- メンション自動返信も生成結果を保持。保存再試行時は新たな会話／記憶の準備・AI呼出しをせず、保持したdraftのpublishを再試行。保存成功／既存返信との重複判定後はpendingを解除。
- 自動AI会話の人物・会話取得、prompt構築、生成後の相手／会話の再照合を背景化。停止・取消・試行予算の条件を維持。旧端末互換ニュースも履歴取得と生成・保存・一覧再取得を背景化し、引用検証・原子的重複排除・日次保存上限を変更していない。
- 日次／週間要約の対象準備、生成前の鮮度照合と生成呼出しを背景化。準備中state・要求ID・画面離脱による取消で古いpreviewを反映しない。ナレッジ下書きの資料検索も新しいasync contextへ追従。ナレッジ編集・昇格等の別の同期保存は今回の対象外。
- 検証: AIPostDraftTestsでINSERT失敗を注入して保存だけ再試行し、API1回・同じID／本文／来歴で保存されることを確認。ニュースのmanual draft経路への入力をAPI前に拒否。関連Core79件と、rolling backupの既検証遅延試験を除く回帰238件成功（件数を合算しない）。
- 指定Simulator UDID向けアプリ全体build成功。既存/tmp/secondbrain-reply-derivedを再利用。途中に並行のブログView分割のprivate参照エラーがあったが、並行変更の修正反映後の最終build成功を確認。Swift構文解析・git diff --check成功。
- 実機の準備取消・入力・連打・送信前preview・保存再試行・日付変更・同期中のスクロールはQUALITY_BACKLOG.mdのPERF-QA-08に集約。実機への導入・起動・AI実通信・AWS書込・デプロイは未実施。
- テスト端末の作成・削除0件。XCTestDevices残容量12K。既存端末データ変更なし。
