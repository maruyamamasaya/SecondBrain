# 学習Webの読取専用配布と本人認証待ち

2026-11-22。要求はMATCH。両Git root・最新AGENTS/CURRENTとLearnleaf指定5ファイル、SecondBrainの配置・検証・運用文書、既存学習実装とSwift mergeを確認。Learnleaf repositoryは読取だけ。既存差分を破棄せず、実機操作・有料AI・commit/pushは実行していない。

## 配布

公開URLは https://d21p2t01zzan3k.cloudfront.net/index.html#/learn 。記事本文は`#/learn/articles/{articleId}`、本人記録は`#/learn/records`。Reactの記録ページ、履歴、過去記事の記録、検索未検出表示、一覧の検索／位置復帰、保存成功表示を補完。時間計測の破棄境界・即時二重送信抑止・null任意配列のmergeを修正。運用データの取得終了を待たず、ログイン確定後に学習を開始する。

公開接続JSONを`--learning-config`として専用配布候補生成へ渡し、`enabled=true/stateWrite=false`で配布。通常deploy.pyは無関係なローカルLambda差分も配布するため使用せず、最新本番templateと静的ファイルを基準に学習差分だけを抽出した。既存Web clientとSecurityHeadersのModify、置換なしのChange Setを確認し適用。LearningScopesReady=true、本文の正確なS3 originをCSPへ追加。Lambda／Worker・AppClient／NotesClient・DBの変更なし。

静的配布はauth.js・learning.js・workspace-modes.js・app.js・style.css・config.js・index.htmlの7ファイル。最初の2回は並行更新をIfMatch前の全件照合で検出し、書込せず再取得。途中のHTML/JS不一致も配布前に検出。整合後の最新本番を保持して条件付き配布し、後続のアイコン取得・説明整理も保持確認。最後の学習初期化と表示追補は3ファイルだけ条件付き更新。最終7ファイルの公開HTTP SHA一致、CSPの正確な本文origin、CloudFront invalidation `I6A9UBR7V2DJJLMDC1WBL55MLS` Completed。Stack UPDATE_COMPLETE。

## 認証

旧本人セッションの学習APIは403となり、画面から再認証へ進めることを確認。Cognitoの新要求には既存openid/email/adminと学習3 scopeが含まれる。Chromeの本人ログイン・MFA画面を開いて利用者へ引き継いだ。資格情報を収集せず、認証の自動代替もしない。

**本人OAuthの新tokenによるGateway→API→425記事一覧／本文／既存記録表示は未受入。** 認証完了を待って検証し、その後に最新記録を再退避してstateWrite=trueへ進む。本番の学習記録PUTは当作業では0。公開設定のfalseと実配信configは維持し、`.local/learning-config.json`も保存して後続deployで設定を失わないようにした。

## 記事

IAM Lambda呼出と署名HTTPによる読取検証は成功。425記事のID・catalog・全本文hashはLearnleaf側の退避と一致。署名HTTP/S3限定CORS、API preflight、匿名401・未紐付け403、古いhash409も成功。このIAM検証を本人OAuth受入とは扱わない。

UTF-8/LF hash・署名先origin・危険HTML／リンクの無害化、表・リスト・相対Wiki Link等はfixtureで検証。画像／図解の取得は行わず未対応表示。数式と複雑な入れ子のMarkdownは制限として残る。記事をDOCUMENTSへ複製していない。

## 記録

Learnleaf側の過去退避はrevision7・284区間だったが、当作業の書込前からrevision21・291区間に更新されていた。全既存284区間のUUID・内容一致、欠落0・変更0を確認。現在の全backupを`.local/learning-release/state-before-write.json`へ0600で退避した。古いrevision7へ戻していない。所有者・旧sub・S3 keyをWebへ埋め込んでいない。

fixtureで全backup＋revisionのCAS、読了／お気に入りと解除、コレクション作成／所属／削除、過去・無関係記録保持、UUID衝突、409・応答欠落のGET再照合、PUT自動再送なし、フォーカス／可視時だけの時間計測、即時二重送信抑止、保存中の離脱拒否が成功。本番の明示保存は本人の読取受入後に行う。iPhone実往復は保留のため未確認。

## 画面・回帰

ローカルfixtureで本文→読了変更→明示保存→独立記録ページ、390／1440 CSS pxの横はみ出し0、Tabフォーカスを確認。ブラウザの倍率を考慮して実測innerWidthを確認し、viewport overrideを解除した。fixtureを実接続成功には算入しない。

初期Web128件成功、実装途中134件成功。最終候補は認証・履歴・未保存編集・プロフィール・AIブログ／レター・学習を含む69件成功。設定Python2件成功。並行変更後のローカル全体検証は142件中141成功・1失敗（`test_admin_user_profiles.cjs`のquick-listによるstable UUID切替。localのuser-profiles.jsは当作業で変更していない）。全体成功とは扱わない。現在のS3配布物全体を再取得し、その成果物を対象とした同じ69件も成功。

本人認証後に、本番のプロフィール切替で学習所有者・記録が変わらないこと、既存投稿の入力・プロフィール・AIブログ／レターの実画面回帰を確認する。投稿の実送信・有料生成は行っていない。iOS test／buildなし、作成・削除したテスト端末0／0、XCTestDevicesは12KB。

## 継続と復旧

認証完了後は読取専用で実記事検索・本文・記録を確認し、最新stateを再退避して書込UIを有効化する。本人の記録は全backup/revisionで明示保存し、無関係・過去記録の前後比較を行う。競合・応答欠落はGETと3者比較し、自動再PUTしない。

直ちに機能を止める場合は学習公開設定のenabled=false/stateWrite=falseをconfig.jsへ反映し、条件付きS3更新とCloudFront invalidationを行う。必要に応じ学習ファイルを`.local/learning-release/`の配布前控えから対象差分だけ戻す。並行更新後の全Webを古い控えで一括上書きしない。追加scopeは残しても機能停止可能。旧API・記事・記録は削除しない。古いstateの無条件復元を行わない。

退避、候補、公開SHA、Change Set、各検証ログはGit対象外の`CloudBackend/.local/learning-release/`。本人state・identity入力は開発文書やGitへ含めない。

## 本人OAuth・実記録保存の受入（継続作業）

本人再認証後、新しい専用ChromeタブでGateway経由の425記事一覧・検索・YAMLとBNFの署名本文／hash検証後表示、本人記録を確認。fixture成功とは区別した実接続成功。並行担当が同じrevision21・291区間を退避してconfigのみstateWrite=trueへ変更していたため、こちらの重複設定配布は事前assertで停止。設定変更のCloudFront invalidation `IAVWF78GE4CKN6E0C8JTCQTOL0` Completedを確認した。

全backup再退避後、BNFで読了・お気に入りを有効にして読書位置とともに明示保存（revision22）、解除を明示保存（revision23）。一時コレクションを作成して保存（revision24）、所属解除を保存（revision25）、自分が作成した一時コレクションだけ削除して保存（revision26）。元の291区間は全件内容一致、無関係な29 progressと既存favorites/collectionsは保持。一時コレクションは残していない。新しいBNFの読書位置と、可視・フォーカス中の実計測区間が追加された。キャンセルを含む未保存の離脱確認も表示・保持を確認した。

その後の並行保存を含む最新読取はrevision31・303区間。元の291区間はすべて内容一致、既存progressの全key保持、一時コレクションなし。並行作業による既存progress更新1件は古いbackupで戻さず保持。@secondへのプロフィール切替でも同じ本人の読了／お気に入りとBNF記録を表示し、元の@myselfへ復帰した。本人tokenを抽出・表示・ファイル保存していない。iPhone実往復と有料AIは実行していない。

## 追加の取得・編集境界修正

独立起動した学習が運用bootstrapのfinallyで再初期化され、編集中の記録が消える経路を修正。resumeを同じ表示に対して冪等にし、遅い運用読込後も未保存入力を保持する追加回帰を実施。学習bundleのみ条件付き配布、公開SHA一致とCloudFront `IF9IZI1OOWU0YM90VT41WBV07` Completed。

並行担当からも本文Failed to fetchと読込中残留の再現報告があり、混雑後の手動復帰だけでは完了にせず学習clientを補強。API開始を650ms以上離し、navigator.locksとAPI origin別の数値時刻だけで複数タブの開始間隔／429待機を共有する。待機中にlockを保持せず、認証のawaitは開始枠確保前に置く。遅い認証が予約済通信を同時解放しない。token変更時は旧待機操作を中止。GETと読取専用のPOST /v2/articles/downloadに限り一時通信失敗／429／502～504を最大2回再取得。PUTや有料POSTは自動再送しない。署名S3 GETも有限回のみ再取得し、認証headerを送らない。APIと本文配信元の失敗段階を秘密値・署名queryなしで診断し、本文失敗後は読込中表示を終了する。hashは契約どおりCRLF→LFのみ正規化し、不正UTF-8を拒否する。

学習全23件成功後、最後の正規化と複数タブ注入を含む重点8件も成功。遅いauth、他タブ429による待機延長、PUT非再送、S3無認証、失敗時loading終了を含む。最終bundleの本番反映・実ブラウザ再受入は以降の追記を参照。

取得修正の最終配布は`learning.js`だけ。公開SHA256は`66c95a1fab00438da4b7481d387cb3e31d8a48daa8a9e3f0b973ead49ee65d83`、CloudFront `I5GXOP09Q3G5436ESV8Y5ZZ3JS` Completed。配布候補・前版・配信照合は`.local/learning-release/client-fix-release.json`等へ保持。本番の新規タブでRAG本文表示→reload後の本文表示を確認し、読込中残留・alert・warn/errorなし。本文配信の許可origin・ID/hash検証を通した表示であり、fixtureではない。本人記録ページの390／1440 CSS pxで横はみ出し0。viewport overrideは解除した。

本番の既存ホーム・プロフィール切替と元選択への復帰は確認。AIブログ／レターの隔離回帰は成功済みで、並行の共通取得担当から本番ブログ／レター本文・ホームの読取成功報告も受領したが、このチャットでの追加の本番既読／投稿実送信はしていない。本番ログアウトは並行チャットが同じ本人認証を利用中のため実行せず、隔離テストで確認した認証更新・失効・遅延応答と区別する。iPhone往復・実機操作・有料AIは保留。この記事取得はネットワークが永続停止している場合まで成功を保証せず、有限再取得後は失敗と手動再試行を表示する。

最終のS3配布物全体を`accepted-final/`へ再取得し、認証・履歴・未保存編集・プロフィール・AIブログ／レター・学習26項目を含む**86件すべて成功**。学習設定Python2件とgit diff --checkも成功。ローカル全体の既報失敗1件をこの結果で未検証のまま解消扱いにはしない。最終集約は`.local/learning-release/client-fix-release.json`。テスト端末の作成／削除0／0、XCTestDevices 12KB。
