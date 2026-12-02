# 階層ハッシュタグ

- 要求はSecondBrainのThought・タグ検索に一致（MATCH）。開始時のGit rootを確認。既存の多数の未コミット変更を保持。
- 本人の選択: AIの発言へ自動付与、自分の発言は編集可能。1投稿3〜4個が目安、最大5個。
- 共通ジャンル4つと12の細分類をThoughtTagPolicyへ定義。新規AI投稿・ニュース・返信・AWS取り込み時に追加通信なしのキーワード分類。最大4個、一致不足時は少数またはなし。過去投稿は変更しない。
- 投稿と同一transactionでタグ保存。SQLite／Memoryとも6個目を拒否。重複付与は冪等。既存のタグ・本文・DB schemaを保持。
- ハッシュタグ表示、ツリー検索、親ジャンルの配下統合検索、候補選択・独自細分類の編集を追加。
- 検証: タグ専用7テスト成功後、返信・クラウド再取り込みの確認も追加してCore全200テスト成功。指定iPhone 17e Simulator向けxcodebuild build成功。git diff --check成功。新UI操作・実機導入は未実施。
- 通常sandboxではSwiftのcache／sandbox-execが拒否されたため、承認済みの権限拡張で検証。
- Simulatorテストは未実施。テスト端末の作成0・削除0。XCTestDevices残容量12KB、UUIDフォルダなし。DerivedData削除なし。
