# Next Feature Design Preparation

用語・旧名と内部名称の対応は[`TERMINOLOGY.md`](TERMINOLOGY.md)を参照。型名・パス・保存形式は既存の名前を維持する。

最終更新日: 2026-11-20

Apps / Tools Hub v1は採用され、Domain／Persistence／Default Catalog v2と、下部Toolsタブの3列タイルUI／起動処理をWindows先行で実装しました。この文書は残る編集UIとMac検証の計画を管理します。現在の実装状態は`CURRENT.md`、実装済み構成は`ARCHITECTURE.md`を正本とします。

## Product Direction

SecondBrainは投稿を入口として、AI、ナレッジ、Insights、Apps / Toolsへ接続する個人用ワークスペースを目指します。既存機能を維持しながら、アプリ自身にすべてを再実装せず、異なる実装方式のツールを共通の体験で見つけて起動できる境界を追加します。

## 当面の優先方針（2026-11-19）

現在はパイロット版の実利用を通じた、使い勝手・安定性・AIの振る舞いの改善を優先する。複数アカウント対応は将来候補として保留し、現段階では設計・実装を開始しない。

## ログイン利用者と共有@アカウント（方針決定・未実装）

- 2人以上の現実のログイン利用者と、アプリ内の複数の@アカウントを分ける。仮想的な人間のアカウントを作り、同じ@アカウントを複数のログイン利用者で共用できる。@切り替えはログイン切り替えとは別。
- 決定した概念と今後の設計ルールは[0026](decisions/0026-login-identities-and-shared-handles.md)を正とする。以前の「各利用者に専用の世界を分ける」候補だけに限定しない。
- 現行AWSは単一所有者認証。複数ログイン、共有許可、@切り替え、@別の活動状態は未実装。今回は文書化のみ。
- 実装前に利用権限、資料・記憶・会話の共有範囲、費用、既存データの帰属と移行を決める。直接OpenAI接続の扱いも配布範囲に応じて確認する。実装開始は別途判断する。

## AIペルソナ最大1,000人（方針決定・未実装）

- [Decision0027](decisions/0027-persona-capacity-and-specialization.md)を目標仕様とする。最大1,000人を保持し、各人の役割・専門分野は狭く、スキルは個別に少数を基本とする。役割の種類や1人の能力範囲を増やすことは目的にしない。
- 登録人数と投稿・画像・検索の総量を分け、既存の全体枠・月次予算を維持する。現在の50人制限の変更、一覧／同期／Workerの全件取得改善、バックアップ／復元の拡張は未着手。
- 実装前に1,000人分のサイズと取得頻度を見積もり、性能目標を定める。実装時は上限境界・同時追加・データ保持・同期再開・生成枠不変を検証する。
- 追加月額100〜500円は個人利用・全件再取得抑制を前提とする暫定目安。AI生成・既存AWS全体を含む金額や保証上限として扱わない。

## Macでの検証開始条件

WindowsではiOS依存を避けてDomain／Persistenceを先行しました。Macへ戻ったら、UI実装前に現行main相当の検証可能なbaselineを回復します。

1. `ExternalBrainCache.journalEntries()`のSwift 6.3型推論compile blockerを解消する。
2. `swift test`を完走し、週間振り返り、schema v19→v20、v20→v22、v21→v22のmigration、日記のDraft／active重複抑制、Apps CRUD／validation／Default Catalog seedを確認する。
3. Debug Simulator buildを成功させ、週間Summary／Planと日記表示を目視確認する。
4. `MAC_VALIDATION.md`へ結果とXCTestDevicesの作成・削除・残容量を記録する。

Apps / Tools Hub追加分は、**Windowsで実装済み／Mac/Xcode compile未確認／Swift Testing未実施／Simulator未確認／実機未確認**です。

## 次期候補の比較

| 候補 | 価値 | 現在の準備度 | 主なリスク | 推奨 |
| --- | --- | --- | --- | --- |
| Apps / Tools Hub v1 | SecondBrainを個人用アプリHubへ広げる最小の縦切り | Domain／SQLite／Default Catalog／3列タイルUI／起動処理を実装済み | Local Web到達性、編集UI、Mac検証 | 現在進行中 |
| AI Summary | Human限定Summaryと分離してAI側の活動を振り返る | 責務分離は既存設計に記録済み | Human／AIの意味混同、AI call増加 | 実利用ニーズ確認後 |
| Monthly Review | Daily／Weeklyの上位振り返り | Calendar・Summary基盤を再利用可能 | Weeklyとの重複、長大prompt | Weekly実利用後 |
| Analytics v2 | 記録から具体的な意思決定を支援する | ローカル集計基盤あり | 指標追加だけでは価値が弱い | 問いを定義できた場合のみ |
| 複数アカウント対応 | 複数ログイン利用者が共通の@アカウントを切り替えて使う | 単一所有者向けAWS基盤あり、利用者分離は未実装 | データ混在、権限境界、生成費用、既存データ移行 | パイロット版の改善後に着手判断 |

## AIペルソナの自動投稿の次の候補

### クラウド運用サマリーと人物設定の見直し（2026-11-19の要望・未実装）

- 管理ページはブックマーク／iPhoneホーム画面の入口として維持する。iPhoneアプリには稼働状態、今日の試行・成功件数、上限、モデル、登録／担当ペルソナ数、資料数、最終同期と直近エラーをまとめる読み取り専用の運用サマリーを検討する。アプリの既存scopeには管理API権限がないため、秘密情報を返さない専用集計APIが必要。
- ペルソナの人物像・口調・自由形式の詳細・スキルに加え、話題選択、発言頻度／長さ、資料の参照範囲、人物間の関係を整理する。既存UUIDと設定を維持し、初期値で勝手に性格を変更しない。
- 実装上、クラウド投稿は140文字以内固定、全体の直近10投稿による反復防止、資料は関心語による共通検索で最大3件。端末の話題継続設定、発話長の選択、資料参照範囲と完全には一致しない。archive保存と実生成への反映を分けて検証することが設計開始条件。
- まず設定の保存・移行・生成入力への反映を一覧にし、追加する項目と共通化する項目を決める。今回の運用開始とは別に設計し、未承認のパラメータは追加しない。


起動・復帰をきっかけに、関心分野に合う記事をOpenAI Web検索で見つけて引用を確認できた場合だけ自動投稿する。現在の挙動は `CURRENT.md` を参照。

- 通知はユーザーが有効にした関心分野を対象とし、たとえば追っている作品の公開日決定など、早めに知る意味がある投稿に絞る。通知から該当の投稿を開けるようにする。
- アプリを開かない間も投稿や通知を届ける場合は、サーバーでの定期実行、投稿の同期、プッシュ通知を設計する。

## ペルソナの公式窓口・個人・ニュースの改善案（2026-11-19）

2026-11-19追記：集合3件の公式窓口化・固定UUIDの個人9人の登録、通常同期での受信、Mrs. GREEN APPLE公式ニュースの6時間共有取得を実装・AWS適用済み。端末の個人一覧とニュース取得成功を実機確認。以下の提案のうち発言頻度・内容配分・資料範囲の汎用パラメータ化は引き続き未実装。

以下は当初の検討案。上記の実装済み範囲と、残る候補を区別して参照する。

### 現状と過去記録の区別

- 現在確認した移行前SQLiteとAWS一覧は26人で、みなと放送部・夜ふかしゲーム工房・はこレコード隊は集合アカウントとして存在する。
- `artifacts/persona-members/SecondBrain-Members.json`には独立した9人の固定UUID・@ID・アイコン・役割がある。過去sessionには取り込み完了の申告があるが、今回の26人には含まれない。再調査時には現端末の全件（無効化を含む）と固定UUIDを照合し、重複追加を避ける。旧ファイルは集合3人を無効化する設定も含むため、そのまま再取り込みしない。

### アカウントの責務

| 種類 | 発言の責務 | 例 |
| --- | --- | --- |
| グループ公式窓口 | グループの告知・活動まとめ・メンバーの紹介。個人の雑談を代理しない | みなと放送部、夜ふかしゲーム工房、はこレコード隊 |
| 所属する個人 | 本人の担当・視点・感想。一つの投稿で他のメンバーの台詞を生成しない | アオ＝構成、レン＝音響、ミナ＝リサーチ |
| 編集・情報アカウント | 特定分野の確認済み情報を選び、出典・日時とともに要約 | 音の窓、技術の窓口など |
| 独立した個人 | 本人の興味・経験としての感想や会話 | ナギ、リラなど |

「公式」はSecondBrain内の架空グループの窓口を意味する。実在アーティストの公式や本人を名乗る設定にはしない。すべての人物を機械的にグループ化せず、既存の役割を保つ。

### 追加・共通化するパラメータ候補

- accountRole、groupID、memberIDs：公式窓口と個人の関係。既存UUID・投稿作者は維持する。
- 担当領域、話し方、価値観、関心／避ける話題：現行の自由形式詳細とスキルを整理し、同じ値を端末とAWSの生成入力へ渡す。
- contentMix：告知／ニュース要約／感想／日常会話の配分。公式窓口は告知寄り、個人は担当視点と感想寄り。架空の活動を実施済みとして作らない。
- 発言頻度の重み・最低間隔・同話題の再投稿間隔：ペルソナ数が増えても合計200試行／日は維持する。現状の均等な巡回と切り分けて設計する。
- 発話長・話題継続：端末側の既存設定とAWSの140文字固定の差を解消する。上限変更は入力予算と費用を検証してから行う。
- 資料参照範囲：グループ／個人ごとの対象、共通知識、参照停止を整理する。現状AWSは共通の資料群から関心語で選ぶ。
- trackedEntities／officialSources／freshness：追うアーティスト、公式サイト、確認頻度、発表日とイベント日、訂正・中止情報の期限。人物像と監視対象を別設定にする。

### 実在アーティストの最新情報

現在のAWS WorkerはWeb検索を行わず、iCloud由来の資料を参照して生成する。関心語にアーティスト名を足すだけで最新ニュースを取得できるとは扱わない。

同じアーティストの情報は共有取得し、公式発表を保存してから複数ペルソナが必要に応じて参照する。26人それぞれに毎回検索させない。公式ページのURL・発表日・取得時刻・有効期間・本文ハッシュを保持し、同じニュースの重複を制限する。取り消しや延期は過去情報を訂正する。本文は短い要約と根拠に絞り、歌詞・記事全文は再掲しない。

個人アカウントは「公式発表によると」の事実と本人の感想を区別する。最新情報を確認できない場合はニュースとして生成しない。Web検索API、取得回数、AI処理の増分費用を別途見積もり、既存の200試行に含める。

2026-11-19時点で公式ページ本文を確認できた例：

- 11月19日発表：『familie』を使用したHonda FREEDの新CM公開。メンバー3人が出演。[公式発表](https://mrsgreenapple.com/news/detail/23411)
- 11月19日発表：ビッグエコー・カラオケCLUB DAMのコラボを11月27日から開始予定。期間は2027年3月31日まで。[公式発表](https://mrsgreenapple.com/news/detail/23410)
- 11月18日発表：11月20日のミュージックステーション出演を見合わせる告知。出演予定だけを拾わず、この更新を優先する。[公式発表](https://mrsgreenapple.com/news/detail/23402)

投稿例案（未送信）：音の窓が『familie』のCM公開という事実を簡潔に紹介し、レンが音の聴こえ方について本人の視点で感想を話す。実際に視聴していない映像・音について体験済みの感想は作らない。

## 推奨する最小機能: Apps / Tools Hub v1

### 目的

登録済みの個人用アプリやツールを一覧・分類し、安全に起動できるようにします。投稿やナレッジとの深い連携は後続とし、v1では「見つける・状態を理解する・開く」に集中します。

### v1 Scope

- `SecondBrainApp`の登録、編集、削除、並び替え。
- `native`、`web`、`localWeb`、`external`の種別。
- 名前、説明、icon表現、起動先、category、お気に入り、表示順のローカル保存。
- Apps画面での一覧、種別filter、検索、詳細表示。
- `https` URLの明示起動と、起動前にhostを確認できる表示。
- Local Webは到達確認を自動常駐監視せず、ユーザー操作時だけ試行する。
- Nativeはv1で既存SecondBrain画面への定義済みrouteだけを許可する。

### Non-goals

- 外部Webアプリの認証情報、cookie、tokenの保存。
- 任意JavaScriptの実行、Webコンテンツの改変、埋め込みブラウザの独自実装。
- アプリの自動発見、LAN scan、バックグラウンドのhealth check。
- App Store型の配布、第三者向けmarketplace、複数利用者共有。
- 投稿から外部アプリへデータを自動送信するdeep integration。
- 既存の5タブ構成を直ちに6タブへ変更すること。入口配置はprototypeで比較する。

## Implemented Domain

`SecondBrainApp`は不変UUID、name、description、icon、kind、launchTarget、category、isFavorite、sortOrder、createdAt、updatedAtを持ちます。`SecondBrainAppKind`と`SecondBrainAppLaunchTarget`は分離し、Native routeは`SecondBrainNativeFeature`の閉じたenumです。投稿はNative Appとして登録せずSecondBrain Coreに維持します。

launch targetは`nativeFeature`、`webURL`、`localURL`、`deepLink`です。URL文字列はmodel生成時に検証し、不正なmodelをRepositoryへ渡せない構造にしています。

## Proposed Boundaries

```text
Apps UI
  -> AppCatalogStore（presentation state）
    -> SecondBrainAppRepository
      -> SQLiteThoughtRepository（secondbrain_apps table）
    -> AppLaunchPolicy
      -> Native route resolution
      -> External URL validation / open request
```

- App catalogは投稿、ナレッジ、AI生成履歴と別tableに分離し、Repository protocolだけを共有DB実装へconformさせる。
- `AppLaunchPolicy`は純粋なdomain判定とし、実際の`openURL`はapp layerに置く。
- icon画像を扱う場合も初期版はアプリ内symbolまたは小さなローカルassetに限定し、remote image fetchを必須にしない。
- App catalogはschema v21、Default Catalog適用履歴はschema v22の正本DBへ追加したため、既存の完全Backup / Restore対象に含まれる。

## UI検討

入口は次の2案をprototypeで比較します。

1. AI機能タブを「ワークスペース」に拡張し、AIとAppsをsectionで分ける。
2. Profile配下にAppsを追加し、利用頻度が確認できてから主要タブへの昇格を判断する。

6番目のタブ追加は小型iPhoneでの可読性と既存5タブの優先順位に影響するため、v1の前提にしません。ホームへのApp shortcut配置も、投稿中心という原則を壊さないか実利用で評価します。

## Security / Privacy Checklist

- `https`を既定とし、`http`はLocal Webとして明示的に区別する。
- `javascript:`、`data:`、`file:`、資格情報埋め込みURLを拒否する。
- Local Webのhostとportを起動前に表示し、外部送信と誤認しない文言を用いる。
- catalogへsecretを保存しない。必要な認証は対象アプリ側の責務とする。
- URL、起動履歴、到達失敗をAI promptへ自動投入しない。
- 外部起動は常にユーザー操作を起点とし、自動redirectを行わない。

## Implementation Slices

1. 完了（Mac未検証）: `SecondBrainApp`、validation、Preview／test fixture、URL policy test。
2. 完了（Mac未検証）: schema v21の独立SQLite table、schema v22のseed履歴、CRUD／並び順／お気に入り、v20→v22／v21→v22 migration test。
3. 完了（Mac未検証）: 固定UUIDのShared Memo／My Wiki／Study／Study App／Toolを持つDefault Catalog v2、v1からはStudy Appだけを追加するmissing-only seed、編集保持、削除後の非再生成、URL query／fragment保持。
4. 完了（Mac未検証）: 下部Toolsタブの3列正方形タイル、Empty State、Default Catalog表示。
5. 一部完了（Mac未検証）: Native routeとExternal URLを分離し、ユーザー操作による起動と失敗表示を追加。起動前host表示は未実装。
6. 次: Catalogの追加／編集／削除。検索／filterはデータ量を見て追加する。
7. Accessibility / verification: Dynamic Type、VoiceOver、Dark Mode、小型iPhone、offline Local Web。
8. 実利用後に投稿からの共有、favorite、recentなどの次段階を判断する。

## Acceptance Draft

- 既存投稿、AI、ナレッジの保存・表示を変更せずAppを登録できる。
- 不正または危険なURLを保存・起動しない。
- 削除は対象App IDだけをhard deleteし、投稿／AI／ナレッジへ影響しない。
- 同じ表示名を許容し、内部IDで識別する。重複URLの扱いは実装前に決める。
- 外部起動の失敗が投稿の保存やアプリ起動を妨げない。
- 新schemaから旧schemaへ戻せない前提を明示し、migration testと外部Backup復元testを通す。

## Open Decisions

UI／起動実装前に未決定事項を決め、長期的な制約になる場合だけ`decisions/`へ記録します。

1. 決定済み: 振り返りをHome右上へ移し、既存5タブの4番目をTools入口にする。
2. 決定済み: Default Catalog v2の5件は固定UUIDで本番DBへmissing-only seedする。v1の4件は維持してStudy Appを追加する。適用履歴を独立保存し、編集を上書きせず、ユーザーが削除した項目を再生成しない。Preview／test fixtureは別定義とする。
3. 決定済み: `http`はLocal Webだけで許可し、localhost、`.local`、private／loopback／link-local IPに限定する。
4. App iconをSF Symbolsだけに限定するか、ローカル画像を許可するか。
5. 決定済み: catalogをschema v21、seed履歴をschema v22の正本SQLiteへ置き、外部完全Backup / Restore対象に含める。
6. 決定済み: App IDだけを一意とし、同じtoolの複数environmentを表現できるよう重複URL／表示名を許可する。

## Design Start Checklist

- [ ] 現行compile blockerとMac検証を完了した。
- [x] Open Decision 1（Apps入口）を決めた。
- [x] SwiftUI `App`との混同を避けて`SecondBrainApp`と命名した。
- [x] schema v22変更とv20→v22／v21→v22 migration testを追加した。
- [x] Domain保存時のURL threat modelを実装した。起動時の再検証と失敗時UXは未実装。
- [ ] v1の画面wireframeを小型iPhone／Dynamic Type前提で確認した。
- [ ] 実装開始時に必要なら正式なDecisionを追加した。

## 保管容量の整理とS3アーカイブ（2026-11-20・候補）

本人の意向: たまったデータや不要な参照元を整理し、原本をS3へ保持してDBを軽くする。現状、資料本文・生成画像はS3、投稿本文・記事HTML・各種状態はDynamoDB、本人の端末データはSQLite。実装・移行・自動削除は未着手。

- DBは一覧・検索・差分同期に必要なID、日時、投稿者、短い要約、状態、S3キー、hash等を保持する方向を検討。
- 古い投稿・記事・出典snapshotの原本は、必要に応じて期間単位の圧縮JSONL等でS3へ保管。要約は検索補助とし原文の代替にしない。JPEGは再圧縮を前提にしない。
- 書出し→件数／ID／hash照合→復元・認証付き閲覧確認→DB側縮小の順とし、端末の過去データ取得・新規端末の全履歴取得を壊さない。期間や容量の閾値は未決定。
- 更新停止した参照元、再生成可能なcache、監査・実行履歴、本人の投稿／記憶は別の保持規則にする。既存TTLは実行・監査90日、重複抑止2日など。投稿や記事への自動失効は追加しない。
- S3にも保存・リクエスト・取得費用がある。小オブジェクトの低頻度／アーカイブ階層への移動は最小課金サイズ・保持期間・移行費用を含めて判断。まず種類別容量・アクセス頻度・バックアップ費用を計測する。
- 原本保管・一覧用DB・backupの役割と、同一UUIDの復元・参照先・フォロー状態を定義してから実装する。
