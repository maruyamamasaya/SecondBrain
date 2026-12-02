# AIペルソナの自然な確度表現

- 要求はSecondBrainのAIペルソナ生成に一致（MATCH）。既存の未コミット変更を保持。
- 「未確認」「確認できていない」「正しいとは言えない」といった断り書きを避け、事実は「です／である」、根拠のある伝聞は「らしい」、解釈は「と思う／かもしれない」等で自然に表す共通指示を追加。根拠や伝える価値のない内容は省略。断り書きの削除による事実化や捏造は禁止。
- AWS domain.build_prompt（通常投稿・専属解説返信等）、workspace会話、blog生成と、ThoughtCoreの投稿・返信に適用。Webのライブ検索にある「未確認と書く」指示を省略方針へ変更。参照資料の内部的な取得範囲・制約は保持。
- 検証: Python構文と共通promptへの指示接続成功。既存の/private/tmp/secondbrain-cloud-venvで履歴4件・Web会話13件成功。ブログ3件中2件成功、1件はtest_quiet_hours_skip_before_ai_or_persona_readsでservice._workerのconfig["model"]欠落（今回の変更箇所以外）。Swiftは標準cacheへの権限エラー後、CLANG_MODULE_CACHE_PATHを/private/tmpへ向け、swift test --disable-sandbox --filter 'PersonaTests|PersonaConversationPilotTests'で46件成功。
- Simulator・XCTestDevicesの作成／削除0。Simulatorテストは実施せず、XCTestDevices容量計測は対象外。
- AWS配布・iPhoneへの導入・有料生成・既存投稿の書換は実施していない。実際の生成文の自然さは配布後の確認対象。
