# 管理Webの人物別画像設定

SecondBrainの既存画像設定をWebへ追加するためMATCH。Git root・CURRENT・関連API・media.eligible/prepare・iPhone設定とテストを照合。既存の多数の未commit変更を保持。

## 実装

- 人物詳細に通常投稿の画像生成ON/OFF、1〜4枚を追加。人物保存時に既存の管理人物PUTへ同時送信。
- APIはgenerateImages/imageCountの片方でも指定された場合、両方を必須としてbool／整数1〜4を検証。省略時は既存値を保持。既存人物のrevisionで競合を防止し、iPhoneの専用images更新と同じ値を共用。
- OFFは枚数選択を無効にするが値は保持。旧未設定データは既存Workerの既定ON・1枚として表示。既存の創作系対象判定、ニュース／公式窓口除外、全体24時間4枚（失敗含む）を維持。ブログヘッダーは別経路で1枚必須という現行仕様をUIへ明記し、この設定の対象と混同しない。
- 保存では生成せず、Worker・生成上限・画像取得APIの変更なし。

## 検証・本番

バックエンド86件、JS7件、node --check、git diff --check成功。管理保存の往復・app設定との共用・省略保持・競合・不正な片方指定や型/範囲/小数・別所有者拒否・非生成の2テストを追加。初回はテスト内media参照のimport不足をservice.mediaへ訂正し全件再実行。本番版＋差分11テスト成功。

最新本番ZIPへ画像設定の検証／保存ブロックだけを適用。API専用Change SetはApiFunctionとIntegrationのみ、UPDATE_COMPLETE。配布ZIP SHA-256: 69a56979671cdf4922a28cdd67ca533de3b522919677e724c5f7b06a6626f236。本番CodeSha256一致、Worker CodeKey保持を確認。管理HTML/JS/CSSをS3配置・CloudFront更新。

本番Chromeで「みなと放送部のミナ」の元のON/1枚を記録し、2枚→OFF→保存、再読み込みしてOFF/2枚を確認。その後ON/1枚へ戻して保存・再読み込みで保持を確認。通常生成対象外の人物で検証し、生成要求・上限変更は行わず。元の画像設定へ復帰済み。人物名・人物像は変更せず。
画面記録: /private/tmp/secondbrain-workspace-deploy/persona-image-settings.jpg。

iOS build・Simulator不要。テスト端末作成／削除0件。XCTestDevices容量は未計測。
