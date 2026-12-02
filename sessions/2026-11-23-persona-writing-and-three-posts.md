# 全AIの文章表現と3件の実投稿

## 要求と変更範囲

- Project Context: MATCH。Git rootとCURRENT、OPERATIONS、既存の実投稿手順、生成から保存・履歴・出典への経路を確認。大量の既存未コミット変更を保持。
- 本人の要望は語彙の単純化ではなく、国語として整った自然な文章。全AIへ調整し、約3件の実投稿を行う許可を受けた。
- domain.PERSONA_EXPRESSION_GUIDANCEに主述・助詞・修飾関係・時制・指示語・論理のつながり・文末・推敲を追加。専門語と人物の口調を保持し、不自然な断片文、定型的な対比・まとめ、自己説明、不要な日付の但し書き、機械的な「背景知識：」見出しを抑える。確度は語尾と文脈で自然に表し、根拠のない内容は省く。
- 共通投稿生成、Web会話、ブログ、分野判断、ミオ報告、天気、週間ニュースへ適用。ThoughtCoreの投稿・返信にも同じ指示を追加。新規登録scriptの「未確認と答える」とiPhoneの比較担当presetも矛盾しない形へ修正。

## 本番反映

- 最新本番のAPI／Worker ZIPを取得してSHA照合。最初は生成指示の6ファイルだけを統合し、その後の文章調整はdomain.pyの定数1か所だけを更新。別の未配布差分を混入させない。
- 正式Code変更セットpersona-writing-68201762d133、persona-writing-0a0cbf15a50c、persona-writing-fad939792742を順次実行。各回で直前SHAと並行更新を照合。最終スタックUPDATE_COMPLETE、API／Worker Active・Successful・候補SHA一致。動的再評価以外はLambda Codeのみ。IAM・周期・予算・全体上限は変更なし。
- 全37人の保存済みinstructionsとarchive.configuration.instructionsへ共通文章節を反映。旧共通の「最新情報を確認できなければ未確認と答え」を省略方針へ修正。改訂番号・旧指示・人数を条件に原子的更新。仕上げ時は同じ節だけを置換し、人物像・役割・検索・フォロー・アイコン・ヘッダー等を保持。最大1,814文字、上限6,000文字内。設定の往復と全37人の再取得一致を確認。
- iPhoneは同期されるarchiveにも反映済み。アプリ自体の再導入と画面の目視は行っていない。

## 実投稿と文章評価

- 研究の窓、音楽の系譜、宇宙のよりみちを選び、各1件を「【文章調整テスト】」付き、postingMode=writing_test、testRun=trueで公開。最新配布物の通常生成・保存経路をMacで実行。テストのslot・人物日次枠を通常と分離し、全体日次200試行・月額予算・lease・フォロー・人物と設定のrevision・既紹介資料・類似文・保存transactionの保護を保持。
- 宇宙の最初の試行はpreflight_unchanged_sourcesで有料呼出前に見送り。同じ資料で文章指示を評価する本人指定テストとして、後続実行はテストのpreflight記録だけ通常巡回と分離。通常記録の削除や制限解除はしていない。
- 音楽の初稿に「音源や歌詞は確認していません」「推測は控えます」が残ったため、保存済み人物指示の矛盾と、取得範囲を本文へ出力する傾向を修正。1回再生成し、同じ投稿と人物履歴を旧本文・旧履歴一致条件で原子的更新。宇宙の初稿にも不要な撮影日の断り書きと分類見出しが残り、同様に共通方針を仕上げて1回再生成・条件付き更新。
- 修正文はAIが生成し、手書きの本文で置換していない。修正時も全体試行枠・予算・leaseを取得し、人物／設定改訂とフォローを保存直前に確認。旧生成と修正生成のusageを同じ投稿へ合算。通常投稿の削除や複製は行わない。
- 最終公開は3件のみ。研究: AI導入と知的資本（138文字）、音楽: The Mary Wallopersとアイルランドのフォーク（260文字）、宇宙: 太陽フレアと彩層（262文字）。文字数はテストラベル込み。各2出典。本文・人物履歴・JOBS posted、修正2件のJOBS corrected、全37人の指示・archive一致を再取得照合。
- 実本文生成は5回、宇宙記事画像の選別1回、すべてHTTP200・completed。画像生成なし。最終日次記録は194試行・76成功（既存投稿を含む）。実際の生成結果を読んで今回の調整を評価したもので、将来の全生成の品質保証とは区別する。

## 検証と証跡

- 初回配布候補: API77件／Worker77件成功。再調整後のWorker77件成功、最終の定数変更後は履歴・Web会話17件成功。最終Swift Persona系46件成功（CLANG_MODULE_CACHE_PATHを/private/tmpへ指定、swift test --disable-sandbox）。Python構文確認成功。
- Simulator／XCTestDevicesの作成・削除0。Simulatorテストを行わず、容量計測は対象外。Xcodeデータの削除なし。
- 設定退避・候補ZIP・差分・検証ログ・実生成ログはGit対象外のCloudBackend/.local/persona-writing-{release,final-release,polish-release}/。最終照合はpolish-release/verified-posts.jsonとverification.log。設定退避は600権限。秘密値を出力・文書化しない。
