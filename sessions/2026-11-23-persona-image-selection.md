# AIごとの記事画像選別

SecondBrainとしてMATCH。Git root、CURRENT・AGENTS・TERMINOLOGY・CODEMAP・TESTING・OPERATIONSを確認。多数の既存変更を保持し、今回の対象だけ編集した。

## 要求と実装

ニュースの無関係な画像・広告・挿絵を抑え、美術担当は紹介作品を見せたいという要求。追加指示により、専用欄をペルソナごとに用意してAPIへ反映し、画像は原則0〜1枚、別の重要情報に不可欠な場合だけ2枚にした。

WebのAI編集に選別方式と自由指示を追加。API検証・省略保持／空文字解除・設定backup・事前見送りfingerprintに接続。通常はcharts、美術系3人はartwork、noneで取得停止。既存美術担当は保存済み設定を変更せず名称による旧設定fallback、新規登録scriptは明示設定する。

許可済み記事hostだけを転送なし・3秒・600KB上限で取得し、広告領域・小画像・ロゴを除いた候補を各記事2枚／合計6枚まで収集。投稿本文・専用指示と候補画像を既存Responses APIへ送る。候補番号のみの構造化出力で、最大2枚、2枚目の具体的な必要理由を要求。各出典1枚まで。画像取得／判定の失敗や予算不足は本文だけ保存し、自動再試行や生成画像の代用なし。旧RSS/cacheのimageURLも無条件には採用しない。月次予算経路とusage精算を再利用し、診断にimage_selection段階を追加。

## 検証

- Python: 画像12、Backend76、backup9、週次11、診断9、美術4の計121件成功。
- Web: 専用欄・下書き・PUT payloadとReactフォーム契約の計11件成功。views.js build成功。
- 旧テストの「RSS／共有画像を無条件採用」という期待を新仕様へ変更。backup単独実行はimport path不足で失敗した後、PYTHONPATHを明示して9件成功。
- [Responses API公式仕様](https://developers.openai.com/api/reference/resources/responses/methods/create)でinput_image／image_url／detailを確認。実API・課金生成・本番配布・ブラウザ目視・iPhone表示は未実施。
- iOSコード・端末独自生成の画像取得経路・保存済み投稿は変更なし。Xcode／Simulator未使用、テスト端末作成・削除0。XCTestDevices容量は未計測。

## 残る確認

本番の最新ZIP／Webへ今回差分だけ統合して配布すること。実記事でグラフ／作品・記事との一致を評価すること。モデルが画像を取得できない場合は全候補が不採用になる保守的な仕様で、必ず画像が付く保証はない。既存の使用状況画面の成果物別概算は追加画像判定tokenを内訳表示しないが、月次台帳とimage_selection診断には記録する。


## 本番反映の追記

本人の追加指示「本番に反映して」により同日反映済み。詳細は`2026-11-23-persona-image-selection-production.md`。上記未配布は実装完了時点の記録。
