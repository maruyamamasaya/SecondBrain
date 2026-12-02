# AIごとの記事画像選別を本番へ反映

本人の「本番に反映して」に基づく作業。SecondBrainとしてMATCH、Git root・CURRENT・実装session・OPERATIONSを確認。既存の別作業の変更を保持。

## 対象と配布

AWSセッション期限切れを検出し、既存signin profileで本人が再認証。既存deployer roleで同一account／stackを照合し、APIとWorkerそれぞれの最新ZIPを退避・CodeSha256一致確認。

- APIはnews_images／domain／generation_preflight／persona_backupの4ファイルだけ変更。
- Workerはnews_images／domain／generation_preflight／ai_generationとservice／weekly_newsの選別呼出の6ファイルだけ変更。
- API ZIPにはai_generationがないため、画像選別のschema定義をnews_images内に置き、Worker専用診断への不要な依存をなくした。挙動とschemaは同じ。
- 正式変更セット`image-selection-20261123-6905e5d8`。UsePreviousTemplate、CodeKey／ApiCodeKeyだけ更新し、他parameterはUsePreviousValue。実変更は両Lambda Code。Integration・5Schedule・ScheduleRoleの表示はARN参照のDynamic再評価のみ、全Replacement=false。更新前にstack parameter／Lambda SHAを再照合して実行。
- 2026-11-23 11:20 JSTの両Lambda更新。UPDATE_COMPLETE、Active／Successful、候補ZIPとのSHA一致を確認。
- Webはindex.html／app.js／views.jsの3ファイル。app.jsの並行更新を2回検出し、各回とも全ファイル事前照合の段階で書き込み前に停止。最新版へ今回の3箇所とフォームだけを再統合して再検証し、If-Matchで配布。HTML最後。既存画像キャッシュ等の並行変更を保持。
- Reactの旧HTML再buildが現行本番views.jsと完全一致することを確認してから、新フォーム契約をbuild。CloudFront invalidation `I9YX48Y8MTCADI60QINA7W2BL8` Completed、公開3ファイルのSHA一致。

## 検証

配布候補API: 設定APIの保持・競合／scopeとbackupの10件成功。
配布候補Worker: 画像12・週次11・診断9・月次予算10の42件成功。
Webの最終統合候補: 個別指示・下書き・PUT payload・Reactフォーム／表示11件成功。

Workerの新テストは最初に管理APIのGETを使用して失敗。本番Workerには当該管理GETがないため、fixture人物のDynamoDB設定を使う方式へ分離して42件成功。管理API保存はAPI候補で別途確認。テスト補助の管理依存moduleはWorker配布ZIPへ追加していない。

本番Chromeの新規タブで本人ログイン済みWebを表示。AI全68人を確認し、「画家と展覧会ノート」の編集→参照資料・外部情報で「紹介する作品・展示の実画像」の選択、専用指示欄、0〜1枚／例外2枚の説明を確認。設定の保存・有料生成は行っていない。

既知UUIDのGetItemで本番の美術系3人を読み、配布済み同一候補の旧設定fallbackにより全員artworkになることを照合。QueryとLambda直接Invokeは既存deployer roleの権限外で拒否されたため、権限を広げず既知キー読取・実ブラウザ確認を使用した。直接Invokeは実行されていない。

## 結果と境界

通常のニュースは記事に関係する図表、美術系3人は紹介作品の実画像。AIごとの専用指示が画像入力APIへ渡る。原則0〜1枚、別の重要情報に必要な具体的理由があるときだけ2枚。失敗・予算不足は本文だけ保存。既存の保存済み投稿の画像や人物設定データを書き換えていない。新規生成から適用。

実際の有料画像判定APIによる意味的な選別品質・自然発生の画像付き投稿・iPhone実表示は未確認。UI／コード配布の成功と区別する。Xcode／Simulator未使用、テスト端末作成・削除0、XCTestDevices容量未計測。

## 証跡・復旧

`CloudBackend/.local/image-selection-release/`へ更新前ZIP／Web、変更前parameter、ファイルdiff、候補ZIP・manifest、候補テスト、backend-verified／web-verified／runtime-verifiedを保持。API SHA256 `5a6c73f8bce04ed8bc4225377df252183a79953a7880f2582699a9d0cc3bb3ae`、Worker `6905e5d84791f2184213a0a4d03734bd00a480f76adf19e5bd3d0e20b5b839b4`。復旧は旧CodeKey／ApiCodeKeyの正式変更セットと、Web最新ETagを確認した対象3ファイルの差分復旧。並行更新されたファイル全体を古い退避物で無条件に戻さない。秘密値・認証token・署名付きURLをGitへ追加しない。
