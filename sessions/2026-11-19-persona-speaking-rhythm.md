# ペルソナの話し方に長短と自然な変化を追加

## 要求と調査

- SecondBrainのAIペルソナ改善としてMATCH。Git rootを確認し、CURRENT／AGENTS／CODEMAP／TESTING、スキルの判断記録、投稿・返信のpromptとアプリの呼び出し元・関連テストを確認。
- 多数の既存の未コミット変更を保持し、今回の変更を追加した。
- 参考: [Googleの会話原則](https://developers.google.com/assistant/conversation-design/learn-about-conversation)、[言語ガイド](https://developers.google.com/assistant/conversation-design/language)。適切な情報量・平易な言葉・適切な場面での表現の変化を参考にした。比率や文字数は本アプリ向けの初期調整値で、研究で保証された値ではない。

## 変更

- 共通のAIPersonaSpeakingRhythmを追加。短め35%（15〜80文字）、ふつう45%（80〜250文字）、じっくり20%（250〜700文字）の候補をプレビュー作成時に一度抽選。プレビュー済みrequestの送信では再抽選しない。
- 投稿・返信・ニュースのprompt versionを9へ更新。明示依頼、必要な説明、人物像を目安より優先。定型的な共感→解説→助言→質問の反復を避け、具体的で平易な伝え方と、自然に終える応答を指示する。
- 自動ニュースの140文字程度という固定指示、自動AI会話の短くという固定指示を解除。記事の事実確認・見送り・出典取得の規則は維持。
- 文字数の実測に基づく強制や切り詰めはしない。保存上限4,000文字は既存どおり。

## 検証

- PersonaTests 43件成功。抽選の全100値、3候補それぞれの投稿・返信・ニュースへの反映、明示依頼・人物像・文字数上限・出典規則の保持を含む。
- 通常のswift testはsandbox外のmodule cache書き込み制限で開始できなかった。CLANG_MODULE_CACHE_PATHとSWIFTPM_MODULECACHE_OVERRIDEを/tmpへ向け、--disable-sandbox --cache-path /tmp/secondbrain-swift-cacheで成功。
- git diff --check成功。実AI通信・自然さの評価・iOS app build・実機導入は未実施。
- Simulator／テスト端末の作成0、削除0。XCTestDevicesは前後とも12 KB、UUIDフォルダなし。Swift PackageのMacテストのみ使用した。

## 実機反映

- ユーザーの追加依頼に従い、接続済みVespera（iPhone 17e）を確認し、対象UDIDを指定して既存の署名設定・DerivedDataでDebugビルド。`xcodebuild ... -destination 'platform=iOS,id=00008150-000C54280E33401C' -disableAutomaticPackageResolution build` が成功。
- devicectlで既存のcom.example.AiTextAppへ上書きインストールし、通常起動成功と起動後のプロセスを確認。
- 導入前後で4.2 MBのSQLite正本と内部バックアップ2世代の存在を確認。アプリ削除・データ初期化は行っていない。
- 実機の画面操作と新しいAI応答の自然さは未確認。今回もSimulator・テスト端末の作成／削除は0、XCTestDevicesは12 KB。
