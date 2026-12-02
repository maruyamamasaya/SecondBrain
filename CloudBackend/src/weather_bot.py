"""気象庁の東京地方予報・東京観測とOpenAIの服装案内を毎時配信。"""
import hashlib
import json
import math
import re
import uuid
from datetime import datetime, timedelta
from urllib.request import Request, build_opener, HTTPRedirectHandler
from domain import Invalid, JST, PERSONA_EXPRESSION_GUIDANCE
import ai_generation
import monthly_budget

ACTOR_ID = str(uuid.uuid5(uuid.NAMESPACE_URL, 'secondbrain:public-persona:tokyo_weather_bot'))
BASE = 'https://www.jma.go.jp/bosai/'
FORECAST = BASE + 'forecast/data/forecast/130000.json'
LATEST = BASE + 'amedas/data/latest_time.txt'

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Invalid('気象庁データの転送は許可しません')

def fetch(url):
    if not url.startswith(BASE):
        raise Invalid('気象庁以外の取得先です')
    with build_opener(NoRedirect).open(Request(url, headers={'User-Agent': 'SecondBrain-WeatherBot/1.0'}), timeout=12) as response:
        raw = response.read(1_000_001)
    if len(raw) > 1_000_000:
        raise Invalid('気象庁データが上限を超えました')
    return raw.decode('utf-8')

def date(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise Invalid('気象データの日時が不明です')
    return result

def measured(row, key, low, high):
    value = row.get(key)
    if (not isinstance(value, list) or len(value) != 2 or value[1] != 0
            or isinstance(value[0], bool) or not isinstance(value[0], (int, float))
            or not math.isfinite(value[0]) or not low <= value[0] <= high):
        return None
    return value[0]

def apparent(temp, humidity, wind):
    if None in (temp, humidity, wind):
        return None
    # Steadman ATの簡易式。日射なし・観測風速をそのまま使う参考推定。
    vapor = humidity / 100 * 6.105 * math.exp(17.27 * temp / (237.7 + temp))
    return round(temp + 0.33 * vapor - 0.70 * wind - 4, 1)

def snapshot(now, read=fetch):
    forecast = json.loads(read(FORECAST))[0]
    issued = date(forecast['reportDatetime'])
    if not -timedelta(minutes=10) <= now - issued <= timedelta(hours=24):
        raise Invalid('天気予報が古いか未来です')
    latest = date(read(LATEST).strip()).astimezone(JST)
    if not timedelta(0) <= now - latest <= timedelta(minutes=90):
        raise Invalid('観測データが古いか未来です')
    url = BASE + 'amedas/data/point/44132/' + latest.strftime('%Y%m%d') + f'_{latest.hour // 3 * 3:02}.json'
    rows = json.loads(read(url))
    candidates = [(datetime.strptime(k, '%Y%m%d%H%M%S').replace(tzinfo=JST), v) for k, v in rows.items()]
    candidates = [(at, row) for at, row in candidates if timedelta(0) <= now - at <= timedelta(minutes=90) and at <= latest]
    if not candidates:
        raise Invalid('新しい東京の観測がありません')
    observed, row = max(candidates, key=lambda pair: pair[0])
    values = dict(temp=measured(row, 'temp', -60, 60), humidity=measured(row, 'humidity', 0, 100), wind=measured(row, 'wind', 0, 100))
    weather, pop, period = None, None, None
    upcoming = []
    outlook = []
    for series in forecast['timeSeries']:
        for area in series['areas']:
            if area['area']['code'] != '130010':
                continue
            times = [date(t) for t in series['timeDefines']]
            for i, start in enumerate(times):
                if 'weathers' in area:
                    outlook.append(dict(start=start, weather=' '.join(area['weathers'][i].split())))
                    end = times[i+1] if i+1 < len(times) else start + timedelta(days=1)
                    if start <= now < end:
                        weather = ' '.join(area['weathers'][i].split())
                if 'pops' in area and start <= now < start + timedelta(hours=6):
                    raw = area['pops'][i]
                    if isinstance(raw, str) and re.fullmatch(r'\d{1,3}', raw) and 0 <= int(raw) <= 100:
                        pop, period = int(raw), (start, start + timedelta(hours=6))
                elif 'pops' in area and now < start <= now + timedelta(hours=12):
                    raw = area['pops'][i]
                    if isinstance(raw, str) and re.fullmatch(r'\d{1,3}', raw) and 0 <= int(raw) <= 100:
                        upcoming.append((start, int(raw)))
    if pop is None and upcoming:
        start, pop = min(upcoming)
        period = (start, start + timedelta(hours=6))
    if weather is None:
        raise Invalid('現在に適用できる東京地方の予報がありません')
    return dict(**values, apparent=apparent(**{k: values[k] for k in ('temp','humidity','wind')}),
        outlook=outlook, weather=weather, pop=pop, period=period, observed=observed, issued=issued, checked=now, observationUrl=url)

def generate(view, model, request):
    payload = {'model': model, 'store': False, 'max_output_tokens': 2048, 'reasoning': {'effort': 'low'},
        'text': {'format': ai_generation.object_format('weather_clothing', {'clothing': {'type': 'string'}})},
        'instructions': PERSONA_EXPRESSION_GUIDANCE + '日本語の実用的な天気bot。服装を最優先に、入力データから次の行動につながる案内を180文字以内で書く。最初に具体的な上着・重ね着・靴などの目安、続いて傘の要否や外出のタイミングを自然な短文で伝える。気温・湿度・風・参考体感温度を服装判断に使い、数値の羅列や計測説明は不要。体感温度は日射なしの簡易推定で個人差がある。降水確率0%を雨が絶対降らない根拠にしない。periodの対象が未来なら現在の雨の根拠にしない。outlookの対象日・時刻を確認し、今日と明日の予報に明確な差がある場合だけ外出日を提案。終日予報から現在の天気や変化の時刻を推定しない。雨の実況・1時間後の雨・警報データは未取得なので「今雨」「1時間後に降る」「危険だから外出禁止」などを作らない。根拠が足りない判断は省く。日時は必要な場合だけ本日・明日・今夜などの自然な表現にする。数字・URL・挨拶・観測地点・発表日時・定型免責は書かない。JSONのclothingだけ返す。',
        'input': json.dumps(view, ensure_ascii=False, default=str)}
    data = request(payload)
    if data.get('status') != 'completed':
        raise Invalid('服装案内の生成が完了していません')
    raw = ''.join(p.get('text', '') for o in data.get('output', []) if o.get('type') == 'message' for p in o.get('content', []) if p.get('type') == 'output_text')
    clothing = json.loads(raw)['clothing']
    if not isinstance(clothing, str) or not clothing.strip() or len(clothing) > 180 or re.search(r'\d|https?://|℃|％|%', clothing):
        raise Invalid('服装案内の形式を確認できませんでした')
    local = view['checked'].astimezone(JST)
    # 予報の変化を示す記号。実況・変化時刻とは扱わない。
    icons = {'晴': '☀️', 'くもり': '☁️', '曇': '☁️', '雨': '🌧️', '雪': '❄️', '雷': '⚡'}
    weather = view['weather']
    symbols = re.sub(r'晴れ?|くもり|曇り?|雨|雪|雷', lambda m: next(v for k, v in icons.items() if m[0].startswith(k)), weather)
    symbols = symbols.replace('後', '→').replace('のち', '→').replace('時々', ' / ').replace('一時', ' / ')
    feel = '' if view['apparent'] is None else f"体感は{round(view['apparent'])}℃くらい。"
    def value(key, unit):
        return '不明' if view[key] is None else f"{view[key]:g}{unit}"
    rain = '不明'
    if view['pop'] is not None and view['period']:
        start, end = (at.astimezone(JST) for at in view['period'])
        days = (start.date() - local.date()).days
        day = '' if days == 0 else '明日' if days == 1 else f'{start.month}/{start.day} '
        end_hour = 24 if end.date() > start.date() and end.hour == 0 else end.hour
        rain = f"{view['pop']}%（{day}{start.hour}〜{end_hour}時）"
    body = (f"本日{local.hour}時ごろ｜{symbols}（予報）｜気温{value('temp', '℃')}｜湿度{value('humidity', '%')}｜降水確率{rain}\n"
        f"{feel}{clothing.strip()}")
    sources = [dict(id='jma-'+hashlib.sha256(url.encode()).hexdigest(), title=title, url=url, kind='web',
        checkedAt=view['checked'].isoformat(), excerpt=json.dumps(view, ensure_ascii=False, default=str)[:4000], sha256=hashlib.sha256(body.encode()).hexdigest())
        for title, url in [('気象庁 東京地方の天気予報', FORECAST), ('気象庁 アメダス東京', view['observationUrl'])]]
    return dict(body=body, sources=sources, usage=data.get('usage', {}))


def run(s, config, scheduled, now):
    actor = s.get('PERSONAS', ACTOR_ID)
    if not config['enabled'] or not actor or not actor.get('enabled') or ACTOR_ID not in s.followed_persona_ids():
        return {'state': 'no_weather_bot'}
    local = scheduled.astimezone(JST)
    day, slot = local.date().isoformat(), 'weather-' + local.strftime('%Y-%m-%dT%H')
    table = s.services()[0]
    try:
        s.transaction([
            {'Put': {'Item': dict(pk='JOBS', sk=slot, id=slot, state='running', personaId=ACTOR_ID, createdAt=s.stamp(), expiresAt=int(now.timestamp())+90*86400), 'ConditionExpression': 'attribute_not_exists(pk)'}},
            {'Update': {'Key': dict(pk='DAILY', sk=day), 'UpdateExpression': 'ADD attempts :one', 'ConditionExpression': 'attribute_not_exists(attempts) OR attempts < :limit', 'ExpressionAttributeValues': {':one': 1, ':limit': int(config['dailyLimit'])}}},
            {'Update': {'Key': dict(pk='SYSTEM', sk='WORKER_LEASE'), 'UpdateExpression': 'SET leaseUntil = :until, leaseOwner = :owner', 'ConditionExpression': 'attribute_not_exists(leaseUntil) OR leaseUntil < :now', 'ExpressionAttributeValues': {':until': int(now.timestamp())+300, ':now': int(now.timestamp()), ':owner': slot}}}])
    except Exception as exc:
        if getattr(exc, 'response', {}).get('Error', {}).get('Code') == 'TransactionCanceledException':
            return {'state': 'duplicate_or_limit'}
        raise
    state, error = 'failed', ''
    try:
        s._generation_budget = monthly_budget.Tracker(s, slot)
        s._generation_budget.check()
        view = snapshot(now)
        generated = generate(view, config['model'], s.request_openai)
        created = s.stamp()
        identity = str(uuid.uuid5(uuid.NAMESPACE_URL, slot))
        s.transaction([
            {'ConditionCheck': {'Key': dict(pk='SYSTEM', sk='SETTINGS'), 'ConditionExpression': 'enabled = :yes AND revision = :r', 'ExpressionAttributeValues': {':yes': True, ':r': config['revision']}}},
            s.follow_condition(ACTOR_ID),
            {'ConditionCheck': {'Key': dict(pk='PERSONAS', sk=ACTOR_ID), 'ConditionExpression': 'enabled = :yes AND revision = :r', 'ExpressionAttributeValues': {':yes': True, ':r': actor['revision']}}},
            {'Put': {'Item': dict(pk='POSTS', sk=created+'#'+slot, id=identity, personaId=ACTOR_ID, personaName=actor['name'], createdAt=created, model=config['model'], budgetMetered=True, images=[], imageState='weather_text_only', postingMode='hourly', **generated), 'ConditionExpression': 'attribute_not_exists(pk)'}},
            {'Update': {'Key': dict(pk='DAILY', sk=day), 'UpdateExpression': 'ADD posted :one', 'ExpressionAttributeValues': {':one': 1}}}])
        state = 'posted'
    except monthly_budget.BudgetStopped:
        state = 'budget_stopped'
    except Exception as exc:
        error = str(exc) if isinstance(exc, Invalid) else type(exc).__name__
    finally:
        s._generation_budget = None
        try:
            table.update_item(Key=dict(pk='JOBS', sk=slot), UpdateExpression='SET #s = :s, finishedAt = :t, errorCode = :e', ExpressionAttributeNames={'#s':'state'}, ExpressionAttributeValues={':s':state, ':t':s.stamp(), ':e':error})
        finally:
            try:
                table.update_item(Key=dict(pk='SYSTEM', sk='WORKER_LEASE'), UpdateExpression='SET leaseUntil = :zero REMOVE leaseOwner', ConditionExpression='leaseOwner = :owner', ExpressionAttributeValues={':zero':0, ':owner':slot})
            except Exception:
                pass
    return {'state':state}
