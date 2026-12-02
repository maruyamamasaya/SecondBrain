# Living Auroraの本番反映・実データ表示確認

## 配布

- ユーザーから本番反映と実データのデスクトップ／モバイル確認を明示依頼。SecondBrainの既存WebなのでMATCH。Git root、CURRENT、AGENTS、OPERATIONS、検証手順、前回配布記録を確認。
- 既存secondbrain-deployerのAssumeRoleとCloudFormation出力で接続先を照合。本番style.cssを退避し、前回stickyタブ配布版との一致を確認。
- `style.css`のみS3へ反映（Content-Type text/css; charset=utf-8、Cache-Control no-store）。別作業の未配布HTML／JavaScript、API／Worker、インフラ、設定値は変更しない。
- 退避・配布候補：`/private/tmp/secondbrain-aurora-release/`。旧CSS VersionId：`7Ljs9g7eHNh1nZUqEKBI9gtwIuIZyOY1`。
- CloudFront invalidation：`I4MDJAVNJ1E5CUUE2584Y9HUC0`、Completed。
- 配布候補とCloudFront実配信SHA256：`ce98fee86b226a49b77c942317f4687eaa2c20effde07f2f7e48f00160c7604b`。

## デスクトップ確認

- 本番URL `https://d21p2t01zzan3k.cloudfront.net/index.html`。既存Chromeタブは別作業が使用中のため、この作業専用の新規タブを開き、既存の正規ログイン状態で確認。認証情報を読み出し・保存しない。
- ブラウザ既存ズームが80%のため、viewport指定を補正し、実際のinnerWidth1440pxで確認。
- ホーム30件、AI62人、資料82件、投稿管理50件、実行履歴50件、運用状況、予算／使用量、システム構成を表示。全8画面でdocument.scrollWidth1440px。実データと背景・本文・一覧・フォーム・状態色の統一を確認。
- ホームの可視画像3枚のcomplete／naturalWidth正常。AI一覧に実アイコンの表示を確認（未表示範囲には遅延取得と頭文字表示あり）。設定モーダル幅1040pxで画面内に収まる。
- scrollY1125pxで共通ナビ上端0px、横はみ出しなし。

## モバイル確認

- 実際のinnerWidth390px／innerHeight843pxで全8画面を表示し、document.scrollWidth390pxで一致。
- 実投稿の改行、画像、タブ・設定メニュー、資料説明、運用表示、設定モーダルを目視。モーダル幅約352px／内部scrollWidth349pxで横はみ出しなし。
- body::beforeのanimationNameがnoneで、モバイルの環境演出停止を確認。確認後viewport overrideを解除。

## 自動検証・制約

- `/opt/homebrew/bin/node --test CloudBackend/tests/test_admin_*.cjs`：83件成功。配布前に実施。
- 初回アクセス時は一時的にFailed to fetchが出たが、再読込後に実データ取得成功。最終確認時にページ内エラーなし。取得失敗とテーマの表示確認は区別する。
- 保存／投稿／フォロー／費用の有料再照会などは行わず、閲覧のみ。ブラウザ通常閲覧による既存のローカル閲覧数記録は通常どおり。
- スクリーンショットは実データを含むためリポジトリに保存しない。`/private/tmp/secondbrain-aurora-release/desktop-production.jpg`、`mobile-production.jpg`。
- Safari・iPhone実機、OSのReduced Motion／高コントラスト／forced-colors切替、実保存／送信は未確認。今回のモバイル確認はChromeの狭幅表示。
- iOSビルド／Simulator／XCTestは対象外。テスト端末作成0／削除0、XCTestDevices未使用・容量未測定。
