# 管理Webの人物別実行履歴

SecondBrainの管理WebとしてMATCH。Git root・CURRENT・既存管理画面、JOBS APIとworkerのstate遷移、parse_generatedを照合。他の未commit変更を保持。

## 実装

- 人物名と結果の2条件で絞り込み。成功=posted/article、見送り=skipped/repeated/cancelled、失敗=failed、処理中=running。中止は内訳で区別。
- 人物名・状態・日本語の説明・開始/完了日時・元errorCodeを表示。本文なしは詳しい理由が未記録と明示。類似投稿は反復判定、cancelledは全体設定の停止/変更という実装上の根拠に沿う。未知の状態・エラーを推測で断定しない。
- 既存GET /v1/jobsのcursorで50件ずつ追加。idで重複排除、実開始時刻で並べ替え。読込件数・表示件数・日時範囲・取得時刻・未読込有無を表示。絞り込みは取得済み分が対象。
- 人物詳細に履歴への直接導線を追加。現在の人物一覧から消えたIDは履歴選択肢へ残し、識別できる短いIDを表示。
- 履歴更新は読込snapshotを取り直し、選択条件は維持。失敗時は前のsnapshot/cursorを保持して再試行可能。
- API/Worker・本番の生成設定は変更なし。静的HTML/JS/CSSのみ反映・CloudFront更新。

## 検証

node --check・git diff --check成功。新規history4件＋認証3件のJSテスト成功。静的画面だけの変更のためバックエンド再テスト・iOS buildは不要。

本番Chromeで50→100→150→200→236件を追加読込し、先頭ページにない失敗1件（夜ふかしゲーム工房、AI応答形式）を確認。ナギ×見送り、該当なし、成功（ブログ記事/投稿）、人物詳細→ナギの履歴8件、人物×失敗を確認。実測幅350pxでフィルター1列・横見切れなし。viewportを復帰。保存・削除・生成・自動投稿の停止は実行せず。

画面記録: /private/tmp/secondbrain-workspace-deploy/persona-job-failures.jpg。
Simulator未使用、テスト端末作成／削除0件。XCTestDevices容量は未計測。
