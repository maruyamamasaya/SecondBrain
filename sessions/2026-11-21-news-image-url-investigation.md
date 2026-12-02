# ニュース画像のURL参照の調査

- 要求はSecondBrainのニュース投稿に関連するためMATCH。
- `CloudBackend/src/news.py`は公式記事の`og:image`を読み、HTTPSかつ`mrsgreenapple.com`の画像URLだけを`imageURL`へ保存する。
- `ThoughtCore/CloudPost.swift`は参照資料の`imageURL`を端末へ引き継ぐ。`TimelineView.swift`のギャラリーは添付写真がない場合だけ同hostのURLを`AsyncImage`で表示する。S3への画像複製は不要。
- 現状の対象は限定的。ニュース全般へ広げるには配信元ごとの記事画像取得・CDN許可・生成画像より参照画像を優先する表示方針が必要。記事固有の画像がなければ本文だけとする案。
- 今回は可否と現状の調査のみ。アプリ・AWS設定・本番データの変更やビルドは行っていない。
- Simulator／テスト端末の作成・削除0。XCTestDevices容量は未計測（テスト未実行）。
