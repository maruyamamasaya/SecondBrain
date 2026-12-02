# 無料公開資料APIのAI10人と画像・出典URL

## 要望と範囲

- Project Context: MATCH。Git root、CURRENT、CODEMAP、TESTING、OPERATIONS、既存登録・共有feed・画像選別・保存／同期経路を確認。大量の既存未コミット変更を保持。
- 本人は前回提案の無料資料API10件それぞれのAIアカウント作成を依頼。追加で画像と参照URLの取得を希望。e-StatはappID未取得と回答し休止作成を明示選択。
- 10人: 絵画の読解室（シカゴ）、工芸と美の来歴（クリーブランド）、数理とAIの前線（arXiv）、生命研究の手帖（Europe PMC）、宇宙探査の記録室（NASA画像）、地図と記憶の書庫（LoC）、世界を読む統計室（世界銀行）、日本の暮らし統計（e-Stat）、生きものの記録帖（GBIF）、発見の系譜（Nobel Prize）。安定UUID、担当APIだけを許可、少し堅めで明瞭な共通文章指示を設定。

## 実装

- open_data.pyに固定9取得先のURL・parse・画像対応を追加。e-Statは人物enabled=false／source.disabled=trueで一切取得しない。appIDの秘密保存経路は未実装で、有効化は別作業。
- public_feedsにopenData形式を接続。解説1,800文字・参照込み1,900文字、各6時間取得／鮮度24時間。確認日を正規化publishedAtとし、dateLabelと本文に対象の制作年代・資料作成日・統計年を残す。新着や今日の発見と混同しない。
- sourcesは47→57件となるため、recordsの50件固定取得をLastEvaluatedKeyによる全件取得へ変更。10人をJST各1成功／日の既存monitor枠へ追加。全体200試行、月次予算、共有lease、フォロー、保存前改訂検査、紹介済みURLの原子的記録を維持。
- シカゴ／クリーブランド／NASAのAPI画像URLを、元資料URL・imageLicense・imageCreditと分離して保持。許可hostと利用条件を検査した候補だけ既存の本文との対応画像選別へ接続。通常RSSの画像を無条件採用する変更は行わない。画像本体のS3複製・生成はしない。GBIFは観察者名・細かな座標を生成へ渡さず、個別記録から個体数・分布変化を断定しない。
- 既存Webは画像からsource.urlへリンクできる。iPhoneは既存のimageURL表示／同期を使い、今回アプリ変更・再導入・画面確認は行わない。既存投稿の画像・出典を遡及変更しない。
- アイコンはAppKit／SF Symbolsで512px JPEGを10件作成。公式ロゴ・人物・文字なし。生成画像APIは未使用。artifacts/persona-open-data-20261124/に再生成scriptとREADME。

## 検証・配布・登録

- 新規6テストを追加。担当隔離、9先parse、画像と出典・利用条件、長い解説、危険画像host、資料対応、cacheページング、休止非取得、37→47原子的登録と冪等性を検証。ローカル関連54件成功。
- 最新本番ZIPを取得・SHA照合。API／Workerともpublic_feeds.py、knowledge_apis.py、knowledge_discovery.py、persona_monitoring.py、news_images.py、public_feed_sources.json、open_data.pyの7ファイルだけを統合。service.py等の未配布ローカル差分は含めない。
- 候補Worker71件成功。候補APIは70件成功・test_worker_passes_individual_image_settings_to_visual_apiの1件エラー。元のApi-before.zipでも同一エラーを再現し、今回導入の回帰ではないことを確認。最終の型防御を加えた後、新規6件を再実行して成功。
- 正式Code変更セットopen-data-personas-8ba367bb886bを実行。UPDATE_COMPLETE、両Lambda Active／Successful・候補SHA一致。IAM・周期・予算の変更なし。参照による既存resourceの動的再評価のみ含む。
- 本番37人の設定hashを取得して保持を検証。新10人のアイコンを非公開S3へ保存・再取得一致後、人物・フォロー・人数を原子的登録して47人を確認。全新人物の指示・有効状態・取得先・archive・icon・follow一致を確認。e-Statだけ休止。
- 本番Workerのkind=public-feedsを1回実行。LLMなし。新9先のうち7成功、2失敗。美術2館は各8作品・8画像、arXiv／Europe PMC／NASA／GBIFは各8資料、Nobelは6資料。NASAは8資料中2件に採用候補画像。LoC／世界銀行は初回取得失敗で根拠待ち、e-StatはwaitingKey。既存feedは47 notDue、既存YouTube巡回12件も正常処理。
- 秘密値を出力しない。退避・候補・検証ログ・設定hash・参照検証はGit対象外CloudBackend/.local/open-api-personas-20261124/。
- 実OpenAIの確認用生成・新規テスト投稿は行っていない。自動生成は既存の定期処理に従う。Simulator／XCTestDevicesの作成・削除0、Simulator検証なし・容量計測対象外。

### 最終の取得確認

- 本番保存データから10人の参照を再取得し、専用API以外の混入なし、参照文字数上限、画像の元資料URL・credit・利用条件・候補検証を確認。
- LoCは公式mapsとsearchの両経路でHTTP403、世界銀行はJP／JPNの両コードで35秒の読取タイムアウトを確認。取得できたように扱わず、既存定期の再試行待ちとして報告する。資料がない間は有料本文生成前に見送る。
