# 残課題の追加修正・第4回（2026-11-22・未検証）

## 範囲

継続依頼「進めて」に対応。SecondBrainの品質改善としてMATCH。Git root、CURRENT、AGENTS、CODEMAP、TESTING、TERMINOLOGY、OPERATIONS、前回までの修正と関連実装・テストを確認。既存・並行変更を保持。テスト後回しの指示に従い、実行テスト・build・構文検査・画面操作・本番照会・配布は行わず、差分を静的確認した。

## P1：同期位置と取込前の検査（PERF-08／PERF-QA-06、SYNC-QA-01）

CloudWorkspacePostPage.validate(after:)で全投稿の原文境界・sequence順・重複UUID・末尾afterを保存前に検査する。従来は1行保存するたびにMAX(sequence)が進み、後続行の順序不正を検出する前にcursorが進んでいた。例えば5→4のページで5だけ保存し、次回4が取得されなくなる経路を防ぐ。空ページ＋hasMoreも進捗のない応答として拒否する。

通常の自動投稿ページも、長すぎる／進まない／巻き戻るafterと空ページ＋hasMoreを取込前に拒否。Web／自動投稿の20ページ上限に達して続きがある場合は、同期完了とせず次回継続を表示する。原文単位の既存transactionとUUID再実行は保持。ページ全体のDB transactionを追加したわけではなく、保存中のDB失敗では保存済みの行までから再開する。

## P1：iPhone認証・通信の世代（SYNC-QA-01／PERF-QA-06）

CloudConnectionのOAuth callback、token交換の失敗、refresh終了、通常APIのtoken待機／応答にsessionGenerationを照合する。旧refreshのinvalid_grantが新ログインのKeychainを消す前に拒否し、旧deferが新refreshTaskを解除しない。ログアウトで認証画面をcancelし、後着callbackから再交換しない。失効通信の後着messageも次ログインへ出さない。Web投稿／会話は送信前と応答時に選択プロフィールも照合する。空token・不正な有効時間を保存前に拒否。

送信済み書込のサーバー取消・rollbackは保証しない。データ受入を旧session／旧プロフィールへ持ち越さず、再取得で確認する。保存済みの投稿・refresh tokenは通常の通信失敗／ロックで削除しない。

## P1：ブックマークの保存後取得失敗（PERF-QA-07／11、MAINT-02）

保存状態の書込成功後に一覧取得だけ失敗した場合を「変更済み・再取得が必要」と表示する。取得失敗時はhasLoadedBookmarksを解除し、再取得成功まで追加／解除を止める。別の書込中にも変更を許可しない。再取得と書込を競合させない。表示済みの一覧は残す。

一覧に進捗・取得失敗・再取得を追加し、読み込み中や失敗を「0件」と表示しない。解除ボタンにも共通の変更可否を適用。新しい永続化形式や楽観的な未確定状態は導入しない。

## P1／P2：フォローの不確定状態と共有表示（IOS-QA-01）

共通フォローボタンの認証変更時に要求IDを更新し、旧finally／旧エラーが新しい処理を上書きしない。変更結果が通信断・取消で不明なら、再取得するまで状態を未確認として変更を抑止する。

CloudConnectionで人物別の要求世代と書込中状態を共有。一覧の一括取得とプロフィール／一覧行のボタンが同じ確認状態を使い、書込前から残っているGET、書込中に返ったGETが確定値を上書きしない。書込が確定または不明になった時点でも旧GETを無効化する。サーバー側のフォロー状態や人物設定の自動変更は行っていない。

## 後日の一括確認

| 対象 | 確認する条件・既存の入口 |
| --- | --- |
| 同期ページ | CloudWorkspacePostTests／CloudWorkspacePostPageの隔離fixture。5→4、不正な後続本文、同一UUID、after不一致、空＋hasMoreで1行も保存されずcursor不変。正常ページ、DB途中失敗・再実行、20ページ超の継続表示。通常の自動投稿も不正afterでimport前に拒否 |
| 認証 | CloudSessionPolicyの既存Core境界とiOSの隔離URLProtocol等。旧refreshを保留しlogout→新login→旧invalid_grant／成功／callback解放。Keychain・busy・session・refreshTask・messageが新ログインを壊さないこと。token待機／API応答中の@プロフィール変更、ロック・5xx保持・空token拒否 |
| ブックマーク | 既存testBookmarkCanBeSavedAndRemovedFromSavedPostsと隔離DB失敗fixture。書込失敗は未変更、書込成功＋一覧取得失敗は変更済み表示と操作停止、再取得で確定。初期読込・0件・連打・画面往復・既存一覧保持 |
| フォロー | IOS-QA-01。GET保留→PUT成功→旧GET、PUT中の別画面GET、PUT結果不明→再取得、logout／新loginと旧応答・旧finally。複数の人物は独立、書込後の確定値を古い取得で上書きしない。変更前の本番フォローを試験で変更しない |

今回は上記テストコードの追加・実行も後回し。実機の性能・破損／中断・VoiceOver、OPS-01／API-01の本番配布照合、共有権限・反応同期・削除通知／ごみ箱・1000人対応等は引き続き残る。課題ID全体の完了や本番解消とは扱わない。

テスト端末作成0／削除0。XCTestDevices未使用・容量未計測。既存Simulatorデータ／DerivedData削除・依存追加・schema変更・実データ変更・commit／push／配布なし。
