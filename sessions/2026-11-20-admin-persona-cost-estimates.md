# AI別のトークン概算費用

- 既存AWS管理機能に一致。本人の依頼により実装・本番反映、実機確認不要。
- usage_dashboard.pyは保存済みmodelもQueryし、token_pricing.pyが本文と検索usageそれぞれをモデル別に換算。整数nanoUSDで集計、USD6桁表示。請求額とは区別。
- 2026-11-20に公式モデルページと料金表を確認。Luna: 入力/キャッシュ/出力=0.20/0.02/1.20 USD/100万、Terra=2.00/0.20/12.00。入力272000超は呼出ごとに入力2倍/出力1.5倍。完全一致2モデルのみ対応。
- https://developers.openai.com/api/docs/models/gpt-5.6-luna
- https://developers.openai.com/api/docs/models/gpt-5.6-terra
- https://developers.openai.com/api/docs/pricing
- キャッシュ内訳なしは通常入力で計算し仮定件数表示。未知モデル・モデル未記録・トークン欠損・不正内訳は未計算件数として合計から除外。全件未計算/一部/0/微小額を区別。過去単価の再現、画像/検索ツール料・税/割引/クレジット・AWS費用・端末生成・未保存試行は対象外。
- 管理画面に人物別概算列/使用モデル、合計、モデル別根拠・適用単価・確認日・公式リンク。人物と期間に連動。
- テスト: バックエンド119件、管理JS18件、JS構文、git diff --check成功。実配布ZIPの集計テスト6件も成功。混在モデル、キャッシュ控除/全量、長文境界、未知/欠損/不正、部分合計、フィルターと微小額を検証。
- 最新本番ZIPの既存集計モジュールが前回配布と一致することを確認し、usage_dashboard.py/token_pricing.pyだけ差替え。Workerや他API実装は保持。UsePreviousTemplate、ApiCodeKeyだけ更新。Change SetはApiFunction CodeとIntegrationのARN参照だけ。UPDATE_COMPLETE、API SHA一致・Worker CodeKey保持を確認。
- API SHA: a0f1ce279e96（先頭12桁）。CloudFront invalidation: IBQ7M0T8VJG2U98OK3BN11VEOV。index.html/app.jsを配布。
- 本番Chrome正規ログインで全体215生成・本文546629トークン・概算0.144284 USD（一部）・計算214/未計算1を確認。リラ: 入力32317/出力1848、概算0.008681 USD（一部）、10計算/1未計算、モデルLuna・キャッシュ0を確認。単価詳細、月/7日切替後の一致を確認。料金照会やAI生成は起動していない。
- 証跡: /private/tmp/secondbrain-estimate-deploy/dashboard.jpg。iOS/Simulator起動なし、作成/削除テスト端末0。既存の並行変更を保持し、commit/pushなし。
