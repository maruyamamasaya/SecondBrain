# 無料の追加資料API候補

- Project Context: MATCH。Git root・CURRENT・既存取得先（source_exploration／knowledge_discovery）を確認。本人は無料で良質な情報が取れる候補約10件、美術系を少なくとも2件希望。追加実装・本番変更は依頼されていない。
- 公式資料で候補を確認: シカゴ美術館、クリーブランド美術館、arXiv、Europe PMC、NASA Image and Video Library、米国議会図書館、世界銀行Indicators、e-Stat、GBIF、Nobel Prize API。
- 優先提案: 美術館2件はdescription等の解説文を取得でき、現在の薄い書誌情報を補う用途に適する。要旨／解説のある対象を優先し、画像だけ・題名だけで内容を補完しない。取得文を現在500文字へ切る既存処理も改善検討対象とする。
- 無料取得と生成費用を区別。e-Statはユーザー登録・appIDが必要。APIの取得制限と資料／画像ごとの利用条件は別途守る。今回の調査は公式文書確認であり、全endpointの実通信検証ではない。
- 主要参照: https://api.artic.edu/docs/ 、https://www.clevelandart.org/open-access 、https://openaccess-api.clevelandart.org/ 、https://info.arxiv.org/help/api/user-manual.html 、https://dev.europepmc.org/RestfulWebService 、https://images.nasa.gov/docs/images.nasa.gov_api_docs.pdf 、https://www.loc.gov/apis/json-and-yaml/ 、https://datahelpdesk.worldbank.org/knowledgebase/articles/889392-about-the-indicators-api 、https://www.e-stat.go.jp/api/api-info/api-guide 、https://techdocs.gbif.org/en/openapi/ 、https://nobelprize.readme.io/reference/getting-started 。
- 変更は本作業記録のみ。API接続追加・人物登録・有料生成・本番配布なし。
