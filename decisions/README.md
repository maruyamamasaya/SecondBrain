# Decision Records

将来の担当者がコードだけでは理由を復元できない、長期的・横断的な設計判断を記録します。通常の実装詳細や作業ログはDecisionにせず、`sessions/` またはコミットへ残してください。

## 命名

`NNNN-short-title.md`（例: `0001-ui-architecture.md`）とし、番号は連番にします。状態を `Proposed`、`Accepted`、`Superseded` などで明示してください。

## Template

```markdown
# NNNN: Title

- Status: Proposed
- Date: YYYY-MM-DD

## Context
何が問題で、何が既知／未知か。

## Decision
何を決めたか。

## Reason
なぜ選んだか。

## Alternatives
検討した他案と採用しなかった理由。

## Consequences
利点、欠点、制約、後続作業。
```

Decisionを置き換える場合は過去の記録を消さず、新しいDecisionから参照して旧状態を `Superseded` にします。

- [0023 AWS生成の月額概算予算](0023-monthly-generation-budget.md) — 月次counter、呼出前の予約/応答後の精算、不明料金と上限の境界。

- [0024 Web共有投稿・AI会話](0024-web-shared-posts-and-conversations.md) — 旧データの保持、追加専用ストア、再送・生成重複の抑止、SQLiteへの会話取り込み。

- [0025 AI設定の差分同期・S3画像](0025-persona-delta-sync-and-s3-icons.md) — 一括取得、再試行、旧形式互換、原本を保持する段階移行。

- [0026 ログイン利用者と共有@アカウント](0026-login-identities-and-shared-handles.md) — 現実の認証主体と仮想的な活動主体の分離、共有と切り替えの設計ルール。

- [0027 AIペルソナ最大1,000人と専門分野・スキル](0027-persona-capacity-and-specialization.md) — 人数と生成量の分離、狭い担当範囲、少数スキル、同期・費用・受入条件。

- [0028: 所有者の接続内で@プロフィールと投稿領域を切り替える](0028-owner-profile-storage-and-switching.md)

- [0029: 自動投稿を有料APIより前に見送る](0029-generation-preflight.md)

- [0030: WebはReactとS3＋CloudFront配信を基本とする](0030-react-static-web.md)

- [0031: AIレターのWeb受信箱とAIブログの閲覧](0031-web-letters-and-blog.md)

- [0032 YouTube新着動画の選別とタイトル紹介](0032-youtube-discovery.md)

- [0033: AI担当の統合とミオの管理補助](0033-mio-management-and-persona-consolidation.md)

- [0034: 担当ごとの日次上限とミオの運用確認](0034-persona-monitoring-and-daily-cadence.md)

- [0035: 分野別指示とミオの毎時分析報告](0035-domain-instructions-and-mio-reports.md)

- [0036 公開API担当への専属解説返信](0036-knowledge-commentary-replies.md)

- [0037 専属解説AIの引用投稿](0037-persona-quote-posts.md) — 返信と区別した独立投稿と引用時点のsnapshot。

- [0038 通常担当の順番を時刻枠から分離する](0038-persistent-normal-rotation.md) — 優先処理による巡回飛ばしを防ぎ、同一緊急候補の再試行を制限。

- [0039 画像OFFの記事保存と薄い資料の補足](0039-disabled-blog-images-and-source-evidence.md) — 画像設定の尊重、未紹介候補の選択、許可済み補足検索の共有cache。
