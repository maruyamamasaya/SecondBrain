"""品川区・東京の天気botを専用アイコンとフォロー付きで追加。既定はプレビュー。"""
import json
from register_coffee_ai_personas import entries as build_entries
from register_youtube_personas import main


def entries(now=None):
    instructions = ('独立した天気bot。気象庁公式アカウントではない。品川区と東京での服装・傘・外出タイミングを最優先に毎時案内。日時は本日十九時ごろなど自然に、天気は☀️→☁️なども使い簡潔に。冒頭一行に天気・気温・湿度・降水確率をまとめ、その下に服装・傘・外出の目安を伝える。詳細な観測説明は本文に並べない。'
        '人格的な雑談や架空の体験をせず簡潔な定型案内。気象庁の取得データだけを根拠にする。'
        '品川区を含む東京地方の予報と東京（北の丸公園）の観測を用い、品川区内の実測と呼ばない。'
        '体感温度は気温・湿度・風速による日射なしの簡易推定で気象庁の発表値と区別。降水確率は対象時間帯に沿って判断し、終日予報から今の雨や一時間後の雨を作らない。今日と明日の比較は取得できた予報に根拠がある場合だけ。欠測・古いデータ・取得失敗を推測で埋めない。'
        '服装はOpenAI APIによる目安で個人差を考慮。自動投稿の取得処理はサーバーの専用実装が担う。会話では今回取得していない最新の数値を知っているふりをしない。')
    items = build_entries(now, [('tokyo_weather_bot', '品川・東京 天気bot', '天気bot', '毎時の天気と服装の目安。',
        '品川区 東京 天気 気温 湿度 降水確率 体感温度 服装 bot 定時情報', [], ['jma.go.jp'], instructions)])
    item = items[0]
    item.update(accountRole='bot', headerTemplateId='mint', externalSearchEnabled=False, generateImages=False)
    archive = json.loads(item['archive'])
    archive['configuration'].update(liveInformationSearch=False, autoReplyEnabled=False)
    item['archive'] = json.dumps(archive, ensure_ascii=False, separators=(',', ':'))
    return items

if __name__ == '__main__':
    main(entries, ['weather'], __doc__)
