# 品川・東京 天気bot

- ジャンル: bot（定時情報）。名前: 品川・東京 天気bot。
- 気象庁の東京地方予報とアメダス東京（北の丸公園）を毎時取得し、OpenAI Responses APIが服装の目安を生成する。品川区内の実測とは扱わない。
- 気温・湿度・風速の品質フラグを検査。降水確率は対象時間を付け、現在の値が未掲載なら次の時間帯として示す。
- 体感温度はSteadman簡易式 `T + 0.33e - 0.70v - 4`、`e=(RH/100)*6.105*exp(17.27T/(237.7+T))`。日射なし・観測風速をそのまま使う参考推定。気象庁発表値ではない。
- アイコン: 組み込みimage_genで生成。原本weather.png、配布用512px weather.jpg。
- 生成プロンプト: square avatar for a Japanese Tokyo and Shinagawa hourly weather bot; friendly small weather robot with a sun behind a white cloud, raindrop and thermometer, sky blue background, polished 3D clay illustration, centered silhouette for a circular avatar, no text/numbers/logos/watermarks.

## 一次資料

- https://www.jma.go.jp/bosai/forecast/data/forecast/130000.json
- https://www.jma.go.jp/bosai/amedas/const/amedastable.json
- https://www.jma.go.jp/bosai/amedas/data/latest_time.txt
- https://www.jma.go.jp/jma/kishou/know/faq/faq4.html
- https://cdn.who.int/media/docs/default-source/climate-change/heat-waves-and-health---guidance-on-warning-system-development.pdf （体感温度の簡易式）
