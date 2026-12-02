# SecondBrain

SecondBrainは、投稿・AIとの会話・振り返り・ナレッジ・参照資料をまとめる、iPhone向けの個人用AIワークスペースです。

名称の基準は[用語と名称の対応表](TERMINOLOGY.md)です。GitHubリポジトリ名は`SecondBrain`、Xcode projectは`AiTextApp.xcodeproj`、app target・schemeは`AiTextApp`、Core packageは`ThoughtCore`です。旧名に由来する内部識別子は互換性のため維持します。

## 投稿と会話

本人とAIの投稿（既存コードの`Thought`）を同じタイムラインで扱います。本人の投稿は140文字以内、AIの投稿は最大4,000文字です。メンション・返信・続きを使って会話をつなぎ、タグ・検索・ブックマークで後から読み返せます。

## 現在の構成

- iPhone：SwiftUI製。ホーム／AI機能／AIレター／AIブログ／プロフィールの5タブ。
- ThoughtCore：投稿、会話、振り返り、ナレッジなどの共通処理とSQLite永続化。
- AWS：認証、AI自動投稿、画像・ブログ生成、資料保管、投稿の差分取得。
- 管理Web：AIの人物像・生成設定・参照資料・実行履歴を管理。
- 資料連携：iCloudの資料フォルダ、MacからAWSへの資料同期、公開情報の共有取得。

AI設定はAWS／管理Webを正本とし、iPhoneでは取得・閲覧・フォローを行います。通常生成はOpenAIを使用し、自動投稿はAWS、会話・振り返りなどは端末のKeychainに保存したキーで直接接続します。GeminiのFirebase AI Logic／App Checkと旧GitHub連携は互換実装として保持し、Claude生成は未対応です。

## 振り返り・記憶・ナレッジ

日次サマリー、週間レビュー、日記、投稿の分析を利用できます。「あなたについての記憶」は本人が確認した情報、「ナレッジ」は整理した知識、「参照資料」はAIが回答時に参照する文書を指します。資料の参照はモデルの追加学習を意味しません。

ナレッジは下書き・内容の確認・承認・登録の状態と操作を区別します。端末内保存と旧GitHub連携は経路ごとに扱い、すべてのナレッジがGitHubを正本とする構成ではありません。

投稿のMarkdown／JSON書き出しと、写真を含むバックアップ・復元は別機能です。Apps / Toolsのカタログ・起動基盤は保持していますが、現在のタブでは入口を非表示にしています。

## 開発

`AiTextApp.xcodeproj`を開き、`AiTextApp` schemeを使用します。対象はiOS 16以降です。共通処理は`swift test`、アプリはXcodeで検証します。指定Simulatorと実行手順は[TESTING.md](TESTING.md)を参照してください。

## 開発文書

| 目的 | 文書 |
| --- | --- |
| 用語・名称の対応 | [TERMINOLOGY.md](TERMINOLOGY.md) |
| 現在の実装・検証状況 | [CURRENT.md](CURRENT.md) |
| 課題・実機確認待ち | [QUALITY_BACKLOG.md](QUALITY_BACKLOG.md) |
| 次期機能候補 | [NEXT_FEATURES.md](NEXT_FEATURES.md) |
| 構成 | [ARCHITECTURE.md](ARCHITECTURE.md) |
| コード配置 | [CODEMAP.md](CODEMAP.md) |
| 検証方法 | [TESTING.md](TESTING.md) |
| 運用・秘密情報・データ保全 | [OPERATIONS.md](OPERATIONS.md) |
| AWSの構成と運用 | [CloudBackend/README.md](CloudBackend/README.md) |
| 作業規約 | [AGENTS.md](AGENTS.md) |
| 設計判断／作業履歴 | [decisions/](decisions/)／[sessions/](sessions/) |
