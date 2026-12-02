# 課題・実機確認待ちの管理先を統一

ユーザー依頼: 課題へ記載し、一か所で一括管理したい。SecondBrainの開発・検証管理としてMATCH。Git root、CURRENT、既存QUALITY_BACKLOG・TESTING・READMEを確認。

既存QUALITY_BACKLOG.mdを管理先として明示し、冒頭にID・優先度・状態・完了条件を持つ実機一括確認キューを追加。AI一覧フォローはIOS-QA-01、追加担当10人のiPhone同期はIOS-QA-02。既存PERF-QA-01/02/04/05、PERF-07、QA-03を参照し、調査段階のPERF-QA-03/PERF-08と実機確認待ちを区別した。従来の番号・詳細を保持し、末尾のIDなしフォロー確認メモをキューへ統合。

CURRENT・README・TESTINGに同じ管理先への入口を追加。今後は課題表を更新し、CURRENTは要点・ID、sessionsは経緯・証拠、TESTINGは方法を担う。実機確認を後日まとめる方針を保持。

文書だけの変更。リンク先の存在・課題ID重複・git diff --checkを確認し、build・テスト・実機操作・AWS変更は行わない。
