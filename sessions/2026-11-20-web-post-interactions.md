# Webのいいね・ブックマーク・閲覧

- 既存Web改善としてMATCH。既存APIにはWebの反応保存境界がないため、ブラウザlocalStorageに範囲を限定して追加。保存先・iPhone非同期を画面に明記。
- いいね／ブックマークは独立した切替。保存失敗は元の状態へ戻し通知する。閲覧は50%以上の可視表示700ms、visible documentのみ、同一投稿30秒重複抑制。全体閲覧数・AI参照数とは別。
- 投稿IDは共有／自動投稿のnamespaceを分離。本文・認証情報は保存しない。
- JS37件成功。反応の独立性・保存・API書込なしを追加検証。
- 静的3ファイル本番配置、配信とのバイト一致確認。退避：`/private/tmp/secondbrain-interactions-20261120210614`。実ブラウザの操作確認は未実施。
- iPhone／API／Worker変更なし。Simulator使用なし。
