# 設定・運用の位置保持とWeb全画面のアイコン

- 既存SecondBrain Web改善としてMATCH。Git root・CURRENT・関連UI／ルーター／テスト・配布方法を確認し、既存・並行変更を保持。
- 本人の追加回答により、アイコンは上部ナビとAWS構成図だけでなく、Web全画面のボタン・見出しへ広く適用する。

## 設定・運用の位置保持

- `retainedPanels`へoverview／usage／timeline／history／architectureを追加。各画面の最後の位置を分離し、従来のホーム・AI・資料・履歴位置保存を維持。
- 本番1440×900相当で、別タブ往復の前後が全5画面で一致：overview716.25px、usage4576.25px、timeline8032.5px、history7591.25px、architecture2626.25px。固定タブ上端はいずれも0px。

## 素材取得とHTML埋め込み

- AWS公式 https://aws.amazon.com/architecture/icons/ の2026-07-31 ZIPからサービスSVG12点を抽出。URL／ZIP内パスはaws-source.jsonへ保存。元の配色・形状を保持し、構成図とサービス一覧の24箇所で使用。
- Lucide公式 https://github.com/lucide-icons/lucide の固定コミット c1a02a04d4f3f7049d44567d62b8b06cff0b9103 から操作用SVG57点とISC／MITライセンスを取得。現行名へ変更された素材の対応もlucide-source.jsonへ記録。
- SVG69個をHTML内symbolへ同梱。静的ボタン・見出し・AWSラベルへuseを追加。icons.jsは動的UIにも装飾アイコンを適用し、文字・aria-label・既存人物画像を保持。旧投稿記号と既存CSSアイコンとの二重表示を防ぐ。
- 外部SVG取得・新規NPM依存・CSP緩和なし。出典／ライセンスをicon-licenses.txtとフッターリンクへ同梱。
- 再生成：`python3 CloudBackend/scripts/embed_web_icons.py`。元SVGはCloudBackend/assets/icons、生成先はadmin。SVG外部参照・script等を拒否し、IDをprefix化する。

## 検証

- ローカルWebテスト93件・SVG検証3件成功。実配布候補の対象11件とSVG3件も成功。初期の失敗は静的HTMLにアイコンが入ったことによるテストの文字列比較と、並行追加されたヘッダー表示用DOMモックのstyle不足を修正して解消。
- localhostの本番基準候補でUI134個／AWS24箇所を確認。架空データで動的投稿操作4個と閲覧数3、実効390px幅でoverflow0を確認。外部APIに接続しない確認用ページは配布しない。
- 本番でもSVG69個・公式AWS24箇所・操作アイコンの描画、5画面の位置復元、390px幅のoverflow0、ナビ上端0・2段のタブ全体が表示されることを確認。viewport変更は確認後に解除。
- 設定値・フォロー・資料本文の変更、コピー・いいね等の実操作なし。単なる表示確認で有料AI生成・Cost Explorer取得を起動しない。

## 配布

- 最新本番を基準にした候補・退避：`/private/tmp/secondbrain-settings-icons-release`。未配布の別作業を含めないよう競合チェック後に配布。
- 対象5ファイル：index.html／style.css／workspace-modes.js／icons.js／icon-licenses.txt。新規資産を先に、HTMLを最後に配置。
- invalidation：`I3BWY7NTFHHEAOF6686TVWIDXJ`。各SHAは同ディレクトリrelease.jsonへ記録。
- iPhone／API／Workerの変更・再配布なし。Simulator／XCTestなし、テスト端末作成0／削除0、XCTestDevices未使用（直前記録12KB）。

## 最終確認

- 後続のプロフィール処理が共有作業ツリーへ追加されたため、再生成テストは入力HTMLそのものとの比較ではなく、生成結果をもう一度生成した結果との一致で冪等性を検証するよう調整。最新の全Web96件・SVG3件成功。
- 配布後に別作業のAIプロフィールヘッダー画像が本番HTML／CSSへ追加された。これを上書きせず、icons.js／icon-licenses.txt／workspace-modes.jsの候補一致、HTMLの69symbol・公式AWS24箇所・icons.js参照、共通CSS差分の残存を最終確認。最新SHAは候補ディレクトリのverified-latest.jsonへ記録。
- CDN更新Completed。localhost確認サーバーはタスク用の起動コマンドとパスを照合して停止済み。
