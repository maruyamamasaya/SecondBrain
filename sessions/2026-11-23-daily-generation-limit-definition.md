# 1日の生成上限の定義確認

- 要求はSecondBrainの既存設定の説明でありMATCH。
- Webの「1日の生成上限」はAWSのsettings.dailyLimit。通常自動生成の全AI共通の試行枠で、最大200。JSTの日付単位。
- service.pyのジョブ予約transactionでDAILY.attemptsを加算する。予約後の失敗・見送りも消費し、予約前の夜間休止・人物休止・人物別成功上限等は消費しない。検索・本文など個々のAPI呼出数ではない。
- weather_bot.pyとweekly_news.pyは同じDAILY枠。定時日次ブログはBLOG_DAILY（最大3試行）、Web手動会話はWORKSPACE_DAILY（200試行）で別枠。通常巡回からブログ生成へ進む経路は通常枠も消費する。
- コードの読取確認のみ。設定変更・実API・テスト・Simulator操作なし。
