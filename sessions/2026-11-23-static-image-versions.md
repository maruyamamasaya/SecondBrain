# 静的画像のURL自動更新

## 要求と変更

静的画像を変更した際も古いブラウザキャッシュを待たず、新しい画像を使う要求。SecondBrain Webの配布改善に一致（MATCH）。Git root・CURRENT・既存配布script・画像参照・テスト・運用文書を確認した。

`CloudBackend/scripts/static_assets.py`を追加。画像のSHA-256から`static-images/<sha256>/<元ファイル名>`を生成し、HTML／CSS／JSの静的参照とstatic-assets.js対応表を生成する。ヘッダー画像の動的URLとプロフィールの選択画像は対応表を参照。ローカル用static-assets.jsは元URLを返し、配布時だけ生成済み対応表へ置換する。元画像名・テンプレートID・保存済み設定は保持する。

通常deploy.pyは配布前に同処理を自動実行する。内容が変わった画像だけURLが変わり、未変更画像は同じURLを維持する。内容SHA付き画像は1年immutable、HTML／JS／対応表はno-store。画像を先に配置しHTMLを最後に切り替える。過去のURLは削除せず、旧画面や復旧時の参照を保つ。限定配布も同じ生成処理を使う手順をOPERATIONS／Web READMEへ記録した。すでに開いた画面へのpush更新は対象外で、配布後の次回読み込みから新URLを利用する。

## 本番反映

直前の本番画像21件と参照元4件（index.html／persona-headers.js／user-profiles.js／preview HTML）を退避。最新本番へ今回のURL差分だけを構成して生成処理を実行した。AWS identityとstack／bucketを照合し、既存4件は全ETag事前確認とIf-Match、新規対応表・内容SHA付き画像はIf-None-Matchで配布した。新画像21件→対応表・参照script→HTMLの順。既存の固定URL画像と過去のファイルは削除・上書きしていない。

公開26件のSHA・Cache-Control一致、CloudFront Completedを確認。退避・候補・公開照合manifestは`CloudBackend/.local/static-image-versions-release/`。API／Worker／DB／認証／保存済み設定の変更なし。commit／pushなし。

## 検証

- Python生成処理3件成功。変更した画像だけ新URL、未変更画像のURL保持、旧URLの画像保持、静的・動的参照の一致、外部URL保持、cache policy、入出力重複拒否を検証した。
- 既存ヘッダー・プロフィール関連Node13件成功、Web全回帰198件成功。
- 通常配布scriptのPython構文、生成済み対応表／参照scriptのJS構文を確認した。
- 本番Chromeで対応表から生成されたURLのSHAと実際のレスポンス本文SHAが一致。プロフィール背景も内容SHA付きink.svgを使用し、decode成功・再取得0B。プロフィール選択用画像も内容SHA付きURLへ変換されることを確認。元画像を試験のため本番で変更せず、変更時のURL更新は隔離fixtureで検証した。
- 最初のDOM検査は相対URLを`/static-images/`で判定したためfalseとなったが、実パス`static-images/<sha>/ink.svg`を確認して正しい条件で再検証した。
- Simulator／XCTestDevicesの作成・削除0件。iOS検証対象外のため容量計測なし。
