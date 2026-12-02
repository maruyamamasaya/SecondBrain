# Web UI改善の課題化

## 要求と対象

ユーザーの「他にUI改善できるところを課題に出してほしい」に対応。直前のWeb版参照資料改善を引き継ぎWeb版を対象とした。SecondBrainのUI品質改善としてMATCH。Git root・CURRENT・CODEMAP・QUALITY_BACKLOGと管理WebのHTML／JS／CSSを読み取り、実装済みのフォルダ・記事件数・検索条件保持・上部タブを重複計上しない。

## 変更

QUALITY_BACKLOGへWEB-UI-01〜07を追加。各項目に優先度、コード上の根拠、修正案、完了条件を記載。操作中の全ボタン停止と未保存確認を先行候補にした。表示の狭幅・結果の見え方は本番再現済みと断定せず、ブラウザでの確認条件を記載。CURRENTへ課題化の入口を追加。

## 検証と境界

文書のみ変更。既存のADMIN／UI／SYNC課題との重複を照合し、git diff --check成功。実装テスト・ブラウザ操作・本番変更・配布はなし。Simulator／XCTest未使用、テスト端末作成0・削除0、XCTestDevices容量未計測。
