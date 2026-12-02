# iPhoneと内部バックアップの指定AI投稿を消去（外部保存先はアクセス待ち）

## 対象と保護

- 本人が削除済み42人の投稿をiPhone・バックアップからも消すよう明示。残存26人と本人の投稿は保持するMATCH。既存42 UUIDを使い、投稿者のkindがhumanなら停止。Git root・CURRENT・AGENTS・OPERATIONSとSQLite／外部backupの実装を確認。
- 接続中のVespera（iPhone 17e、UDID `00008150-000C54280E33401C`）を特定。通常領域と別プロフィール領域、各ローリング2世代・歴史的退避の計8 DBを調査。
- Graceful termination後もアプリ起動を検出したため、直接書戻しはガードで停止した。この時点でDBの書戻しはしていない。アプリ上書き導入は実施。その後、強制終了と停止確認をしてDB／WALを取り直し、最新データから候補を再作成。
- 最新の通常2領域は削除対象628投稿、保護対象371投稿。8ファイルでは削除対象は延べ1966投稿。画像・レターと参照関係も対象を限定し、保護対象の本文・写真・レター等のSHAと外部キー整合性を前後照合。secure_deleteとVACUUMでページ内の残留も除去する。

## 実施済み・待機状態

- Python選択消去処理を追加。境界・本人保護・写真と他人の返信の保持を含む2テスト成功。取り出した候補8 DBは整合性・保持SHA一致を確認済み。
- Mac上に残っていた同アプリの移行・プロフィール退避8 DBも対象だけ消去。作業コピーを含むMac上24 DBで対象投稿残存0を確認。
- アプリにDEBUG限定の保守用転送を追加。通常のDBを開く前に候補と元DB／WALのSHAを全件確認し、検証済みの8ファイルだけを反映する。未完了ジョブがあれば通常起動前に処理し、失敗時はCoreを開かず終了して不用意なWAL適用を防ぐ。
- 実機build成功、保守機能付きアプリを上書き導入、候補8 DBをアプリDocumentsの専用作業領域へ転送済み。uninstall・アプリデータ初期化なし。
- 最初はLockedで起動できなかったが、本人のロック解除後に端末上で8 DBへの反映が完了（status=applied）。再取得した8 DBで対象投稿・レター残存0、整合性・外部キー検査成功。通常2領域では42人の628投稿を消去。本人・残存AIの元371投稿と写真・レターを保持し、同期で増えた2投稿も保持（現在373投稿）。
- 最初の再取得でファイルSHAが変わっていたため上書きせず調査。通常同期による保持側の2投稿追加であり、元の329投稿の本文は不変。以後は正常起動後の追加を認め、元の全保持レコードが同じ内容で存在することを本文・投稿者・写真・レター別に照合した。

## 外部バックアップ・確認待ち

- 保存済みbookmarkはiPhoneのFiles専用領域の「Thoughts」フォルダ。Macから直接編集できないため、アプリが既に持つsecurity-scoped bookmarkでAiText Backupだけを転送し、編集後に元SHA・DB整合性・manifestのsize／SHAを確認して戻すDEBUG保守機能を用意。ロック解除後に実行したが、保存済みbookmarkのstartAccessingSecurityScopedResourceがfalseで取得できなかった。外部バックアップの中身は未確認・未消去。本人へ「設定 → バックアップ → バックアップ保存先を選択」でThoughts親フォルダを再選択するよう依頼。
- iPhoneミラーリングも試したが、解除中のiPhoneが使用されているため接続不可と表示。端末のロック解除を迂回したり、パスコードを操作したりしていない。
- FinderのMobileSync/BackupはOSがアクセス拒否。存在内容は未確認。本人へ端末全体backupまで対象か確認中。iCloudの端末全体backupは直接編集する手段を確認していない。
- AWSのon-demand backupは0件。PITRは35日、2026-11-19以降の復旧履歴が有効。特定投稿だけを編集できないため、PITRを残すか復旧履歴ごとリセットするか本人へ確認中。回答前には変更しない。

## 再開用

- 作業ファイルはGit対象外・0700の`.local/iphone-erasure-20261123/`。個人データはコミットしない。
- iPhoneローカルのジョブは完了・作業フォルダ削除済み。`phone-verification.json`と`verify_live_phone.py`が端末の8 DB再取得検証。**既に完了しているので古いlocal-jobを再適用しない。新規投稿を古い候補で上書きしない。**
- その後`--export-selected-backup-erasure`を付けて起動し、Documentsの専用フォルダを取得する。各DBをsanitize_persona_sqlite.pyで処理してmanifestを更新、戻して`--apply-selected-backup-erasure`で反映する。各モードは通常処理・有料AIを実行せず終了する。
- Simulator／XCTest未使用。テスト端末の作成0／削除0。既存DerivedDataを再利用し削除していない。

最終確認: Pythonの選択消去テスト2件成功、実機build成功、git diff --check成功。Simulator／XCTest未使用、テスト端末作成0／削除0、XCTestDevices残量12KB。外部保存先・Finder・PITRの確認待ちを完了扱いにしない。
