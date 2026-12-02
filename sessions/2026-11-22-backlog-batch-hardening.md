# 残課題の一括修正（2026-11-22・未検証／未配布）

## 範囲と現在地

依頼「残る課題も一気にすすめて」に対応。SecondBrainの品質・データ保全としてMATCH。Git root、AGENTS、CURRENT、CODEMAP、TESTING、TERMINOLOGY、OPERATIONS、課題表と前回までの修正、対象実装・関連テストの場所を確認。既存・並行変更を保持し、依存やschemaを追加せず、具体的に追跡できた不具合をまとめて修正した。

本人のテスト延期を維持。テストコードの追加・実行、build、構文検査、ブラウザ／Simulator／実機確認、本番照会・配布は今回行っていない。コードと呼出し元の読取・差分／末尾空白確認のみ。以下は実装状態であり、検証済み・本番解消ではない。

## 一括修正

| 対象・課題ID | 修正した経路と結果 |
| --- | --- |
| SQLite snapshot（QA-01、PERF-QA-03／10） | 公開createSnapshotで保存先を先に削除せず、同じdirectoryに一時snapshotを完成させてからrenameで置換。失敗時は従来の保存先を保持。稼働中の正本DB・WAL・SHMとそのsymlink aliasを保存先として拒否する。内部rolling backupの既存方式は維持 |
| 外部backup世代切替（QA-01、UI-18、PERF-QA-03） | 同一process内の作成を直列化。世代回転の失敗時に新snapshotを削除せず一時領域へ戻して旧世代を復元し、巻戻し自体が失敗した場合は新旧の残留物を保全してrecoveryRequiredを返す。.saved-latest／.saved-previous残留時は次の作成を止める。確定後の掃除失敗も残留物を勝手に削除しない |
| 復元準備／入力検証（PERF-QA-10、UI-18） | pending／markerの存在をmetadataで確認し、権限・読込失敗を「存在しない」と扱わない。markerのないpendingを無視して起動・新規DB準備へ進めず保全側で停止。symlink検査のmetadata失敗も無視しない。manifest読込を64KiB以内、SQLite schemaを正の対応versionへ限定 |
| iCloud資料（CORE-01、UI-08、IOS-QA-04） | refresh世代を検索・本文取得へ引継ぎ、フォルダ変更／更新後の古い抜粋・原文を使わない。試験検索・索引パス取得・保存先解決を背景へ移動。検索画面で進捗・重複抑止を追加し、語句変更・フォルダ更新・画面終了では旧結果を破棄する。フォルダ変更途中の旧資料は送信せず状態を表示 |
| iPhoneのAI設定／資料設定（UI-06、SYNC-QA-01） | 取得世代を照合し、再ログイン・別人物への遷移で旧結果／旧finallyを反映しない。認証変更で表示を消し、未ログインを明示。資料設定応答の人物IDを照合し、二重取得を抑止 |
| Web投稿（WEB-UI-07／10／13） | 再送用IDをsessionStorageへ保存できなければPOSTせず入力を保持。HTTP成功後に再送情報の掃除だけ失敗した場合は保存済みと案内し、再送ボタンを出さない。応答の最低限の形も確認。認証終了前のsubmit／finallyが次sessionへ反映・busy解除しない。結果不明の再送は従来の同一IDを保持 |
| Webフォロー（WEB-UI-01／07） | 結果不明を古い状態へ確定rollbackせず「要確認」にして変更を止め、更新後の取得成功で解除。書込中・直前のGETに対する世代保護を維持。表示callbackだけの失敗は保存済みと区別。人物設定revisionとフォロー状態は独立して扱い、古い設定の保持で最新フォロー取得値を失わない。未確認をariaのmixedと文章でも表示 |
| Web一覧／認証終了（WEB-UI-01／02／08／13） | feed・refreshの旧結果とfinallyをsessionへ限定。認証終了時にbuffer／cursor／一覧／thread／共有refreshをリセットし、旧refreshが新Promiseを解除しない。開いているdialog・AI入力・API key入力を閉じて消去し、操作中controlsを元のdisabled・labelへ戻す。旧操作のfinallyが新処理のcontrolsを上書きしない |
| 文書／案内（DOC-01、MAINT-03） | 現行iPhoneにないAI編集を促す資料画面の説明を訂正。snapshot・復元停止／退避保全・資料検索の境界をCODEMAP・ARCHITECTURE・OPERATIONSへ反映。過去sessionの実績は書き換えない |

送信済み書込のサーバー取消、全同期の一括transaction、別process／別端末による外部backup同時作成の排他を保証する変更ではない。Webの結果不明時に、保存済み・未保存を推測して再生成しない。

## 後日の一括検証キュー

| 対象 | 追加・再実行する条件 |
| --- | --- |
| snapshot | ThoughtTimelineTestsのsnapshot／backup群、CloudPersonaSyncTests。既存保存先ありでsnapshot／rename失敗→保存先不変。正本／WAL／SHM・alias指定は書込前拒否。正常置換・再open・写真／関係保持 |
| 外部backup | 世代切替の各move失敗、新snapshot退避失敗、旧latest／previous復元失敗、掃除失敗、残留検出、2つの作成要求。新旧backupと一時snapshotを保持し、未確認の退避を自動消去しない |
| 復元 | ThoughtDatabaseStartupTests／WorkspaceRestoreIntegrationTests。markerなしpending・metadata読込拒否・symlink・manifest過大・schema0／負数／未来。既存DB／WAL／SHM・候補・退避を保全し、未確認状態で空DBへ進まない |
| iCloud | KnowledgeRetrievalStatusTestsの既存7状態と実iCloud隔離fixture。検索保留→フォルダ変更／refresh、本文取得保留→変更、長い索引一覧、文字入力変更／検索連打／画面終了。古い抜粋を送らず、0件と未準備・失敗を区別 |
| AI設定 | 取得を保留→logout／新login／別AI→旧応答、旧finally。誤った人物ID、通信断と再試行。YouTube設定表示・閲覧専用方針を維持 |
| Web投稿 | test_admin_workspace.cjs。storageのset／get／remove拒否、正常投稿・不正応答、保存後一覧失敗、認証終了／新loginと旧結果・旧finally。同一ID再送・元返信先とAI保持。有料生成は隔離fixtureのみ |
| Webフォロー | 変更結果不明→ボタン抑止→一覧更新で確定、旧GET／revision逆転、保存成功後callback失敗、logout／新loginと旧結果。実データのフォローを検証のため変更しない |
| Web操作境界 | test_admin_ui_safety.cjs／navigation／workspace群。操作中→認証終了→新操作→旧finally、元からdisabledの保持、dialog閉鎖・secret入力消去、feed／refreshの旧応答、旧Promise終了で新処理を解除しない |

## 今回の一括修正後も残るもの

- **実行検証**：上記と前4回の後日キュー。既存UI10失敗／backend3失敗の再切分け、実機性能、容量不足・破損・中断、実iCloud、VoiceOver・大きい文字・Safari等。テスト延期中なので完了にしない。
- **本番整合／配布**：OPS-01とAPI-01の最新API／Worker／IaC artifact照合、今回までの未検証差分の配布単位確認。過去の別機能の配布記録だけで今回の反映済みとはしない。
- **設計・機能追加**：ACCOUNT-01の複数ログインと共有権限、SYNC-01の反応の端末間同期、ADMIN-09の削除通知・ごみ箱・復旧設計、SCALE-01の1000人規模、Apps / Toolsの管理・全導線等。現行の制約を小修正で対応済みとは扱わない。
- **保守**：MAINT-01の巨大ファイルの段階的分離、MAINT-02の残る互換経路、MAINT-03／DOC-01の全過去文書照合。変更と無関係な全面リファクタリングは混ぜていない。

## 作業記録

コード7ファイル（Core2・iOS3・Web2）と関連文書を更新。件数は今回触ったファイルであり、既存未commit差分全体の行数を今回の実績として数えない。テスト端末作成0／削除0。XCTestDevices未使用・容量未計測。既存Simulatorデータ・DerivedData・実データの削除なし。依存追加・schema変更・commit／push／配布なし。
