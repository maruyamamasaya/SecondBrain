# Learnleaf本番接続の確認

ユーザーの本番接続・配布指示により、両repoのGit root、AGENTS/CURRENT、Learnleafの最新INTEGRATION・公開接続設定・配布記録を確認。MATCH。追加実機操作・有料AI生成は引き続き保留。

## 実環境で確認した状態

- Learnleaf v2は配布済み。本人binding、Web client許可、API/S3の限定CORSを確認。旧APIと保存領域は維持されている。
- SecondBrain実stackはUPDATE_COMPLETE。Web clientに3学習scopeが設定済み。LearningScopesReady=true、LearningContentOriginはLearnleaf S3の正確なorigin。本番CSPにも含まれる。
- 最新本番を退避し、学習差分だけの7ファイル候補を作成。ETag条件付き配布の事前比較でindex.htmlの並行変更を検知し、書込前に停止した。こちらから二重配布・上書きしていない。
- 並行チャット「学習機能を接続・デプロイ」で読取専用7ファイルの配布・CloudFront更新が完了していたため、その最新版を読み取り再確認。HTML/app/auth/navigation/learning/configの6ファイルはS3とCDNがバイト一致。学習タブ・一覧／本文／学習記録ページを提供する設定はenabled=true/stateWrite=false。
- 本番APIは`https://3ya3wqx954.execute-api.ap-northeast-1.amazonaws.com`、Web originは`https://d21p2t01zzan3k.cloudfront.net`。Web clientは`74o392pocvogbadm2t167iju4l`。本文originは`https://learnleaf-personal-files-kaaenjxmx8tj.s3.ap-northeast-1.amazonaws.com`。

## 読取検証

Learnleaf担当のread-only検証scriptを、出力先だけSecondBrainのGit対象外領域へ変更して利用。LambdaへのIAM呼出と、実ブラウザOAuthは区別する。本人principal、未紐付け拒否、catalog ID/metadata、バックアップ形式、署名HTTP・S3 CORS、記事更新409、匿名401、Gateway preflight、全425本文hash一致を確認。

初期配布時の控えrevision7から本人記録が更新されていたため、過去snapshotへの復元は行わず、現在のrevision21・291学習区間・29 progressを新しい読取基準として保護した。今回のscriptはGETと記事downloadだけで、学習記録PUT・AI endpointを呼ばない。本文の一時取得は検証終了時に清掃。

配布候補の認証／navigation／React読書／学習39テスト成功。現在の作業ツリー全体では135件中134成功・統計の別差分1件失敗。無関係な変更を本番候補へ混ぜない。退避・検証・候補・配信hashは`CloudBackend/.local/learning-production/`（Git対象外）。

## 本人再認証待ち

Chromeで本番の学習画面と旧scopeによる403を確認し、「再認証」から3学習scope付きのCognito Authorization Code＋PKCEログイン画面へ到達。本人のパスワード／MFA入力が必要なため、ユーザーへブラウザ上でのログインを依頼。tokenやパスワードを取得・表示していない。ブラウザでの記事閲覧の成功は、この段階では未確認。

配布・API読取検証とOAuth受入完了を混同しない。記録書込は無効を継続し、本人記録への試験PUTはしない。iPhone往復・モバイル表示・位置精度・学習時間の実機受入は別途。Simulator／XCTestDevices作成・削除0、iOSテストなし。

## 同一Web内の統合方針の継続確認

利用者が「同じSecondBrain Web内に学習タブと配下ページを作る」方針で進めると再確認。最新CURRENTでは読取専用の配布状態を保持。Learnleaf側はiPhone用共通ログインも実装・API許可済みだが、実機受入は保留。既存Chromeの本番確認タブを再確認し、まだCognitoの本人ログイン画面のためOAuth受入は継続待ち。タブを保持し、認証の迂回・追加配布・実機操作・AI生成は実施していない。
