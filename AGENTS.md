# AI Agent Guide

このリポジトリでは、ソースコード・設定・テストを実装状態の正本とします。文書と矛盾した場合は実物を再調査し、「実装上の事実」「意図された仕様」「過去の判断」「不具合」を区別して文書を直してください。

## 用語方針

- 画面・開発文書の名称は`TERMINOLOGY.md`に従う。投稿の旧称投稿／ツイート／思考メモを新しい表示名に使わない。内部識別子と履歴は保持する。

## 言語方針

- ユーザー向けのアプリ内表示と開発ドキュメントは、プロンプトの言語にかかわらず日本語を基本とする。
- API、Swiftの型名、ファイル名、パス、GitHubの固有用語など、正確性や検索性のため必要な技術語は英語のままでよい。

## Project Context

- **Project Name:** プロダクト名は`SecondBrain`。GitHubリポジトリ名は`SecondBrain`、Xcode projectは`AiTextApp.xcodeproj`、現在のアプリ表示名は`SecondBrain`、Core package名は`ThoughtCore`。
- **Purpose:** 投稿（既存コードの`Thought`）を中核として、人間とAIペルソナの会話、振り返り、Knowledge、参照資料、個人用Apps / Toolsへの入口を統合するiPhone向け個人用AIワークスペース。本人の投稿は140文字以内、AIの投稿は最大4,000文字とする。
- **Primary Stack:** Swift 5 language mode／Swift 6 package、SwiftUI、Combine、Foundation、SQLite、iOS 16以降、Xcode project + Swift Package。Firebase Apple SDKをapp targetで利用する。
- **External Services / APIs:** AWSは単一所有者のCognito認証、Lambda／DynamoDB／S3による自動投稿・資料管理とiOSのペルソナ連携・投稿差分取得を提供する。AWS用OpenAI keyはSecrets Manager、端末の手動生成・要約等の直接Responses API用keyはKeychainへ保存する。Macの選択フォルダは専用OAuth認証で資料差分同期する。GeminiのFirebase AI Logic + App Check、旧参照資料／KnowledgeのGitHub互換実装は保持するが、通常生成はOpenAI、通常資料取得はiCloud／AWSを使う。複数利用者向けアカウント・全データの双方向同期・Claude生成は未実装。
- **Main Domains:** 投稿の入力検証・Timeline・soft delete、Mention／Reply／Continuation／Conversation、AIペルソナと生成、日次サマリー／週間レビュー／Journal、Tag／Search／Analytics、SQLite永続化・旧JSON migration・内部／外部backup・restore、Markdown／JSON Export、参照資料、ナレッジ下書き／Review／Promote／Quality、iOS accessibility。
- **Expected Work:** 上記領域のiOS UI、ドメイン／repository、外部API境界、秘密情報管理、データ保全、テスト、ドキュメント、運用改善。Apps / Tools Hub、AI派生情報、同期、共有など、SecondBrainの目的に沿う新領域も追加調査のうえ対象になり得る。
- **Clearly Unrelated Examples:** 別製品固有のNext.js管理画面やWebゲーム、Android専用画面、別サービス固有のDB table／route、存在しない別プロジェクト名・固有class・固有directoryを前提にした変更。この例は新機能を制限するホワイトリストではない。

## Web開発方針

- Webの新規画面・大きな改修はReactを基本とし、ビルドした静的ファイルを既存のS3＋CloudFrontから配信する。
- 認証・投稿保存・AI生成・秘密情報を使う処理は既存のCognito／API Gateway／Lambda／DynamoDB等へ接続する。ブラウザへ秘密情報を埋め込まない。
- 現行WebはReact（共通操作・AI／資料／投稿一覧・統計・主要画面／非制御フォーム・AIブログ／AIレター・学習）の表示層と、既存HTML／JavaScript／CSS・保存controller／互換adapterの併用構成。移行範囲と手順は`CloudBackend/web-reading/README.md`を参照。小さな修正のたびに全面移行せず、既存の認証・URL／履歴・入力途中の状態・保存データを保護して段階的に移行する。
- Next.jsのサーバー実行や配信基盤変更は標準にしない。必要な要件が生じた時に既存AWSでの対応と比較し、設計判断を記録する。
- アニメーション・画面遷移・ドラッグ操作等はブラウザ側で実装できる。動きだけを理由に配信基盤を変更しない。読みやすさ・操作応答・モバイル性能を優先し、動きを減らす設定（prefers-reduced-motion）に対応する。
- 実装前に対象画面の目的・主要導線・読み込み／空／失敗／再試行・完了条件を整理する。詳細は[Decision 0030](decisions/0030-react-static-web.md)を参照。

## Project Context Guard

ユーザー要求を受けたら、**ファイル変更、パッケージ追加、DB変更、破壊的コマンド、commit、pushなどの実装操作を始める前**に、要求と上記Project Contextの整合性を判定します。判定に必要な、Git root確認、文書・manifest・directory・コードの検索などのread-only調査は実施できます。

### MATCH

現在のプロジェクトと明確に関連する要求です。既存の作業手順に従って通常どおり進めます。

### UNCERTAIN

このプロジェクトで実現可能だが、新技術・新領域・大きな構成変更を含むなど、文脈だけでは判断しづらい要求です。自動的に拒否せず、関連文書、実装、manifest、履歴、テストを追加調査してから作業可否を判断します。正当な新機能であることを確認できればMATCHとして進めます。確認後も重要な前提が不足する場合は、変更前にユーザーへ確認します。

### MISMATCH

明らかに別プロジェクト向けであると高い確信を持てる要求です。別プロジェクト名、別製品固有機能、固有ファイル／class名、明確に異なるplatform、複数の矛盾したsignalを総合して判断します。`SQLite`、`React`、`API`、`Docker`、`Python`、`Swift`、`database`などの一般技術名や単一keywordだけではMISMATCHにせず、迷う場合はUNCERTAINとします。

MISMATCHの場合は直ちに作業を停止し、次を行いません。

- ファイル変更・新規ファイル作成
- パッケージ追加・DB変更
- destructive command
- commit・push

応答には、`Current Project`、Mismatchと判断した理由、prompt内の不一致要素、`No files were modified`を簡潔に記載します。

## Repository Boundaries

- 作業開始時に`git rev-parse --show-toplevel`で現在のGit rootを確認し、対象がこのリポジトリであることを確かめます。
- 原則としてGit root外のファイル、および隣接・別リポジトリを読み書き・変更しません。
- ユーザーが別リポジトリの操作を明示的に依頼した場合だけ、その対象と境界を確認してから例外として扱います。
- pathや作業対象に疑義がある場合は変更せず、追加調査またはユーザー確認を行います。

## 開発の5原則

作業範囲ゲートで対象を判定したうえで、新規依頼・追加指示・作業再開のたびに、着手前に以下の本文を必ず読む。範囲内のすべての依頼で、開発上の最優先原則としてこの順に実行する。

1. **まずすべての前提を疑う。** 達成したい目的、要求の根拠、現状との一致を確認する。
2. **まず不要な部品と作業をなくす。** 目的に不要な機能、依存、手順を作業対象から外す。既存の原本、データ、証跡は保全する。
3. **残ったものを簡単にする。** 必要な機能と工程を、要件を満たす最も単純な構成にする。
4. **必要な検証・保全を満たし、作業時間を極端に短くする。** 変更範囲に必要な検証に絞り、既存の手順を活用する。
5. **自動化は再実行可能なスクリプトにして実施する。** 既存のスクリプトを優先し、実行後は結果を期待値と照合する。

## 課題・文書管理

- 変更前に[SecondBrainの課題表](QUALITY_BACKLOG.md)で既存IDと詳細原本を確認する。該当する課題がなければ起票する。複数プロジェクトに関係する課題は原本の担当を一つ決める。
- 詳細は担当プロジェクトのMDを正本とする。AIは作業前にMDを読み、要求・判断理由・仕様・検証結果・未検証の範囲を記録する。実装済み、合意のみ、未検証を区別する。原本を先に更新し、一覧を揃える。
- スプレッドシートとHTMLは人向けの要約・索引とする。説明セル・段落・項目ごとの表示文字数は原則120文字以内とし、詳細が載るMDの参照を添える。共通課題表を使う場合は、1課題1行にID・プロジェクト・要約・状態・原本参照を載せ、詳細欄も改行のない1行要約にする。
- 既存資料を要約する際は、詳細をMDへ移し、内容と参照の一致を確認してから要約する。既存のID、原本、データ、証跡を保全する。
- CodexとClaude Codeは同じMD原本を参照する。共通ルール変更時はこの文書と[Claude Codeの入口](CLAUDE.md)の参照先を確認する。

## 作業開始時

1. `CURRENT.md` を読む。
2. この `AGENTS.md` のルールを確認する。
3. 必要に応じて `ARCHITECTURE.md` を読む。
4. コードの場所は `CODEMAP.md` から探す。
5. 検証方法は `TESTING.md` を確認する。
6. 環境・起動・運用・配布の変更では `OPERATIONS.md` を確認する。
7. 設計判断が関係する場合は `decisions/` を確認する。

推奨導線は `CURRENT.md` → 必要な専門文書 → `CODEMAP.md` → コード検索 → 対象コードです。

## コード調査時

全ファイルを順に読む前に、`rg`、`git grep`、IDEのシンボル検索、language serverなど利用可能な検索を使います。関数名、型・クラス・Component名、Route/API path、DB table、環境変数、エラーメッセージ、feature名、test名、`TODO|FIXME` を手掛かりにしてください。

```bash
rg "FeatureName|TypeName"
rg "/api/example"
rg "DATABASE_URL|TODO|FIXME"
git grep "error message"
```

検索結果から **入口 → 主要処理 → データアクセス → 外部依存 → テスト** の順に、呼び出し元・呼び出し先を確認してから変更します。一般的な流れは、文書を読む → キーワード検索 → 関連コード特定 → 呼び出し関係確認 → 関連テスト特定 → 変更 → 検証です。

## 作業中

- 既存仕様を尊重し、コードだけから仕様を決めつけない。
- 不明点を推測で固定せず、必要なら「未確認」と記録する。
- 要求に関係する範囲だけを、小さく安全に変更する。
- 不要なリファクタリング、依存更新、機能追加を混ぜない。
- 実装前に関連テストを探し、変更の境界を把握する。
- 将来の担当者が理由を推測できない重要判断だけ `decisions/` に記録する。
- 認証情報、署名情報、トークン、個人情報を文書やコミットへ含めない。

## このMacのiOS開発端末方針

- Simulatorは既存の **iPhone 17e／iOS 26.5／UDID `EB3A49ED-6553-4D7E-B933-387951643EAB`** に統一する。
- Simulator向けのビルド・起動・テストではUDIDを明示し、既存端末を再利用する。`xcodebuild`は`-destination 'platform=iOS Simulator,id=EB3A49ED-6553-4D7E-B933-387951643EAB'`を指定し、`simctl`も`booted`ではなくこのUDIDを指定する。Xcode GUIでも同じ端末を選択する。
- テストでは`-parallel-testing-enabled NO -maximum-parallel-testing-workers 1 -maximum-concurrent-test-simulator-destinations 1`を指定し、並列テストによる端末の複製を避ける。
- 別のSimulator端末の作成やOSランタイムの追加・更新は自動で行わない。指定端末が見つからない場合やXcode・プロジェクトとの互換性に問題がある場合は、代替端末を作成・選択せず、理由と必要な対応を報告する。
- 実機確認が必要な場合は、接続されているiPhone 12 mini・iPhone 13・iPhone 17eを利用する。接続状況と実機の識別子を確認して対象を指定する。
- 既存Simulator内のアプリやテストデータは、ユーザーの明示的な依頼なく初期化・削除しない。`simctl erase`、アプリのuninstall、データコンテナ削除などによるリセットも行わない。
- 以下のストレージ管理規定も引き続き適用する。タスクで新規作成された`XCTestDevices`のUUIDフォルダの後片付けと、既存Simulator内のデータ保護を区別する。

## Xcodeのストレージ管理

iOS／macOSプロジェクトの検証では、Macのストレージ消費を最小限にします。

- 変更内容の確認にビルドだけで十分なら、`xcodebuild test`は実行しない。
- テストが必要な場合は、既存のSimulatorを1台だけ使用する。
- 並列テストを無効にし、`-parallel-testing-enabled NO`と`-maximum-parallel-testing-workers 1`を指定する。
- 同じテストを理由なく繰り返さない。
- 新しいSimulator、テスト端末、ランタイムを必要なく作成・ダウンロードしない。
- テスト開始前に`~/Library/Developer/XCTestDevices`の既存フォルダ一覧と容量を記録する。
- テスト完了後、そのタスクによって新規作成された`XCTestDevices`内のUUIDフォルダだけを削除する。以前から存在するデータは削除しない。
- Xcode、Simulator、またはテスト処理が実行中の場合は削除せず、状況を報告する。
- DerivedDataなど、ほかのXcodeデータを削除する場合は事前にユーザーへ確認する。
- 最後に、作成・削除したテスト端末の数と、`XCTestDevices`に残っている容量を報告する。

## 作業終了時

変更に応じて `TESTING.md` から必要な検証を選び、実行結果、差分、未検証範囲を確認します。その後、次を必要な場合だけ更新します。

- 毎回: `sessions/` に簡潔な作業記録を残す。
- 状態変更: `CURRENT.md`
- 構成変更: `ARCHITECTURE.md`
- 主要コード配置変更: `CODEMAP.md`
- 検証方法変更: `TESTING.md`
- 起動・環境・配布方法変更: `OPERATIONS.md`

## 文書の役割

- `CURRENT.md`: 今どこまでできているか。
- `NEXT_FEATURES.md`: 次期機能の候補、未決定事項、設計開始条件。
- `ARCHITECTURE.md`: 現在システムがどう動いているか。
- `CODEMAP.md`: どの主要コードがどこにあるか。
- `TESTING.md`: どう検証するか。
- `OPERATIONS.md`: どう起動・運用・デプロイするか。
- `decisions/`: なぜ重要な設計を選んだか。
- `sessions/`: 過去に何を調査・変更したか。
- `README.md`: 人間向けの概要と入口。
