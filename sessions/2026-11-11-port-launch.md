# PORTからの起動連携
Date: 2026-11-11

## Request
Vesperaの全自作アプリをPORTの「すべて」から開く。

## Investigation
対象はSecondBrain（com.example.AiTextApp）。既存保存データ・機能の変更は対象外。

## Changes
通常起動専用のURLスキーム `port-secondbrain://open` を登録。
既存アプリへ同じBundle IDで上書きインストール。アンインストール・初期化なし。

## Files Changed
対象アプリのInfo.plist、またはproject.ymlと生成済みXcode設定・Info.plist。
アプリの処理・データモデルは変更していない。

## Validation
実機署名build成功。ビルド成果物のBundle ID・URL登録を照合。
Vesperaへinstall・launch成功。PORTのSystemURLOpenerによる実機URL起動は別途PORT側記録に集約。
今回はURL登録と配布の検証。アプリ内部の全機能・ログイン後の閲覧・全回帰suiteは未実施（処理コードの変更なし）。

## Result
PORTから開く入口を登録した実機版へ更新。

## Remaining Issues
ログイン後の内容閲覧など、アプリ内部の手動操作は未確認。
