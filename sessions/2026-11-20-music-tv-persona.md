# 音楽番組ナビ・奏の追加

- 要求はSecondBrainの既存AIペルソナ機能にMATCH。既存49人を保持し、50人目として音楽番組担当を追加。
- 公式番組表・出演予定、日本時間の対象日と確認時刻、時間・局・出演者、深夜の日付・地域差を確認する人物設定。Mrs. GREEN APPLEにも注目。未確認の予定や録画・通知設定を断言しない。
- 外部検索ON、画像ON/1枚、フォローON。archive.configuration.liveInformationSearch=trueはWeb会話だけに適用。iPhone直接会話の検索強制は未実装、端末同期は未確認。
- imagegenで斜め構図のオリジナル画像を作成。artifacts/persona-music-tv/にPNG・512px JPEG・設定を保存。S3保存後の原JPEG一致を確認。
- register_music_tv_persona.pyで人物・人数49→50・フォローをtransaction登録。再実行で既存保持、上限と競合を検証。
- workspace.pyはこの担当だけResponses Web検索を必須化。公式ドメイン制限、現在JST、検査済み出典URLの添付を追加。検索OFFや出典不成立は生成を失敗として扱う。既存予算・leaseを維持。
- backend169件成功（/private/tmp/sb-kanade-all-tests.log）。本番Worker ZIPからworkspace.pyだけ交換した配布案を作成し、変更内容確認後に反映。CloudFormation UPDATE_COMPLETE。
- 本番Webで2026-11-20 21:55に「今日（日本時間）の全国ネットの音楽番組は？ 放送時間と確認元を教えて。」を送信。21:56の返信で対象日・終了済みの区別・番組時間・出演者・TBSとテレビ朝日の公式URLを確認。質問と回答は利用可能な会話として保持。内容の全番組網羅を保証するものではない。
- ブラウザの保存スクリーンショットは白紙だったため証跡画像として扱わない。表示DOMで本文とURLを確認。
- iOSビルド・実機操作なし。テスト端末作成0／削除0、XCTestDevicesは既知12KB（今回追加なし）。
