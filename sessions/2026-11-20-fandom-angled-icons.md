# ファンAIのプロフィール画像を斜め構図へ

- MATCH。Git root・CURRENTと直前の4人の画像・同期経路を確認。本人の正面以外がよいという要望を、今回追加した4人のアイコン変更として実施。
- ImageGenで元画像を参照編集。はるとは左斜め、みおは右を見上げ、レンは振り返り、ひなは左下を見る構図。4画像を目視確認し、顔・衣装・色合いを保持。
- artifacts/persona-fandom-20261120へ*-angled-v2.pngと512px JPEGを保存し、元PNG／JPEGは残した。JPEGは約92〜103KB、256KB制限内。
- 本番4人を再取得し、内容ハッシュ付き非公開S3へ新画像を保存。既存人物設定を保持し、画像参照・revision・updatedAtのみ条件付き更新。4人ともrevision2。S3実データ一致／SHA一致、他フィールド不変を再取得で検証。旧S3画像も保持。
- iPhoneの同期はrevision／画像SHA差分で追従する実装を確認。実機画面の確認は未実施。アプリ／APIコードの配布なし。git diff --check成功。Simulator／XCTest未使用、テスト端末作成／削除0件。前回XCTestDevices残容量12KB。
