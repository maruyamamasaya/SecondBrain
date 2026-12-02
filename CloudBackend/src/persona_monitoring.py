"""投稿とは独立したミオの運用確認。外部AIを呼ばず共有された公式情報だけを評価する。"""
import hashlib
import re
from datetime import timedelta
import public_feeds
from domain import JST

DAILY_PERSONAS = {
    '9b2952d8-7ecc-5803-9efd-19411f95a0a8': '文化の標本室',
    '2245d0e0-0f86-5e44-9478-b9ce3c6a3c9e': '新刊の余白',
    '6d05995e-634e-54d3-aa29-bc3a766a4bee': '音楽の系譜',
    '187eb56c-62f9-5cc5-a6b0-93ef0d2b5683': '研究の窓',
    '9594a323-3d2f-595e-90c3-b16197db0686': '小民藝だより',
    'e0ec537e-24e8-552d-91f1-a8b819c985cc': 'カルチャー散歩の律',
    '4551c5cf-81fc-5c7e-b048-da30b84368b5': '品川くらし便のまち',
    '664650ee-19e6-5c2c-b5d6-b6d54956a677': '鹿児島だよりのなぎ',
    '41eb5156-e74f-5a61-9562-e95fe8e4ef31': '育児道具帖のこはる',
    'fc432123-7a34-5144-b39c-2d18dcd4de3e': 'モード便りのリネ',
    '9640e019-a722-5bf4-b78d-296f006e62a9': '流行の余白',
    '59c8453f-dfdf-58bd-ae50-f245742f6ca3': '暮らしの公報係ふみ',
}
from open_data import DEFINITIONS, ACTOR_IDS
DAILY_PERSONAS.update({ACTOR_IDS[key]: name for key, handle, name, *_ in DEFINITIONS})
# メディアの「速報」では例外にしない。既存の担当・地域別の公式配信だけ。
OFFICIAL = public_feeds.MONITORED_SOURCE_IDS
CRITICAL = re.compile(r'大(?:雨|雪)特別警報|暴風(?:雪)?特別警報|大津波警報|(?<!大)津波警報|'
                      r'震度[５６７567]|噴火警戒レベル\s*[３４５345]|噴火速報|'
                      r'避難指示|緊急安全確保|(?:自主回収|リコール|使用中止)|臨時休館|臨時休室|開催中止|公演中止|上映中止|販売中止|営業停止')


def day_key(actor_id, now):
    return now.astimezone(JST).date().isoformat() + '#' + actor_id


def normal_posted(s, actor_id, now):
    if s.get('PERSONA_DAILY', day_key(actor_id, now)):
        return True
    # 配布当日も既存の成功履歴を尊重。空本文や見送りは消費しない。
    today = now.astimezone(JST).date()
    return any(public_feeds.date(p.get('createdAt', '')) and
               public_feeds.date(p['createdAt']).astimezone(JST).date() == today and
               p.get('postingMode') != 'urgent' for p in s.persona_history(actor_id))


EXTRA_SOURCES = {
    '9594a323-3d2f-595e-90c3-b16197db0686': {'mingeikan-emergency', 'caa-recall-emergency'},
    'e0ec537e-24e8-552d-91f1-a8b819c985cc': {'tobikan-emergency', 'mot-emergency'},
    'fc432123-7a34-5144-b39c-2d18dcd4de3e': {'caa-recall-emergency'},
    '9640e019-a722-5bf4-b78d-296f006e62a9': {'caa-recall-emergency'},
}
CRAFT_RECALL = re.compile(r'食器|陶磁器|カップ|皿|茶碗|漆器|織物|染物|布製|家具|鍋|調理器具')
MODE_RECALL = re.compile(r'被服品|衣類|衣服|化粧品|美容|コスメ|シャツ|スカート|靴|バッグ|香水')


def recall_actor(item):
    text = item['title'] + ' ' + item.get('excerpt', '')
    if CRAFT_RECALL.search(text):return '9594a323-3d2f-595e-90c3-b16197db0686'
    if MODE_RECALL.search(text):return 'fc432123-7a34-5144-b39c-2d18dcd4de3e'
    return '9640e019-a722-5bf4-b78d-296f006e62a9'


def official_ids(actor):
    # None（全般）は全ての警報を受け持つ意味にはしない。
    ids = set(actor.get('publicFeedSourceIds') or []) & OFFICIAL
    if actor['id'] == '41eb5156-e74f-5a61-9562-e95fe8e4ef31':
        ids &= {'pigeon'}
    return ids | EXTRA_SOURCES.get(actor['id'], set())


def urgent_items(actor, feeds, now):
    result = []
    if not feeds.get('enabled'):
        return result
    for source in feeds['sources']:
        if source['id'] not in official_ids(actor) or source['stale'] or source['state'] != 'ok':
            continue
        for item in source['items']:
            # 現在の警戒レベルを繰り返す定時予報は、新しい噴火・警報ではない。
            if source['id'] == 'kagoshima-volcano' and re.search(r'降灰予報[（(]定時[）)]', item['title']):
                continue
            published = public_feeds.date(item.get('publishedAt', ''))
            effective = (public_feeds.date(item.get('observedAt') or '')
                         if item.get('publicationPrecision') == 'day' else published)
            if source['id'] == 'caa-recall-emergency' and recall_actor(item) != actor['id']:
                continue
            body = item['title'] + '\n' + item.get('excerpt', '')
            if (not published or not effective or not timedelta(0) <= now - effective <= timedelta(hours=2)
                    or not public_feeds.safe_url(item['url'], source['hosts'])
                    or re.search(r'訓練|テスト配信|試験配信', body) or not CRITICAL.search(body)):
                continue
            event_id = hashlib.sha256((actor['id'] + source['id'] + item['sha256']).encode()).hexdigest()
            result.append({'eventId': event_id, 'personaId': actor['id'], 'publishedAt': item['publishedAt'], 'detectedAt': effective.isoformat(),
                'source': {'id': 'feed-' + source['id'] + '-' + item['id'], 'sha256': item['sha256'],
                           'title': source['name'] + ': ' + item['title'], 'url': item['url'],
                           'publishedAt': item['publishedAt'], 'checkedAt': source['checkedAt'],
                           'kind': 'publicFeed', 'excerpt': body[:500],
                           **({'publicationPrecision': 'day', 'observedAt': item.get('observedAt')} if item.get('publicationPrecision') == 'day' else {})}})
    return result


def check(s, now):
    """既存5分起動のうち10分枠で1度。停止・夜間も確認するが生成はしない。"""
    table = s.services()[0]
    epoch, slot = int(now.timestamp()), int(now.timestamp()) // 600
    old = s.get('SYSTEM', 'MIO_MONITOR') or {}
    if int(old.get('slot', -1)) >= slot:
        return old
    # 途中失敗でも次の5分起動で再試行できる。予約のまま成功扱いにしない。
    try:
        table.update_item(Key={'pk': 'SYSTEM', 'sk': 'MIO_MONITOR_LEASE'},
            UpdateExpression='SET leaseUntil = :until',
            ConditionExpression='attribute_not_exists(leaseUntil) OR leaseUntil < :now',
            ExpressionAttributeValues={':until': epoch + 120, ':now': epoch})
    except Exception as exc:
        if getattr(exc, 'response', {}).get('Error', {}).get('Code') == 'ConditionalCheckFailedException':
            return old
        raise
    import domain_workflow
    domain_workflow.reconcile(s)
    followed = s.followed_persona_ids()
    all_actors = s.catalog('PERSONAS')
    actors = [a for a in all_actors if a['id'] in DAILY_PERSONAS]
    watched = set().union(*(official_ids(a) for a in actors if a.get('enabled') and a['id'] in followed))
    if watched:
        public_feeds.refresh(table, now, source_ids=watched, interval_seconds=600)
    feeds = public_feeds.snapshot(table, now)
    pending, statuses = [], []
    for actor in actors:
        active = actor.get('enabled') is True and actor['id'] in followed
        events = urgent_items(actor, feeds, now) if active else []
        pending.extend(e for e in events if not s.get('MONITOR_URGENT_USED', e['eventId']))
        limited = normal_posted(s, actor['id'], now)
        previous = s.get('GENERATION_PREFLIGHT', actor['id']) or {}
        statuses.append({'personaId': actor['id'], 'name': actor['name'], 'active': active,
            'normalDailyLimit': 1, 'normalPostedToday': limited,
            'state': 'paused' if not active else 'daily_limit' if limited else 'awaiting_turn',
            'urgentSourceIds': sorted(official_ids(actor)),
            'lastGenerationState': previous.get('state', 'not_checked'),
            'retryAfter': previous.get('retryAfter', 0),
            'urgentCoverage': 'official_feeds' if official_ids(actor) else 'not_connected'})
    jobs, _ = s.query('JOBS', limit=10, reverse=True)
    config = s.get('SYSTEM', 'SETTINGS') or {}
    import monthly_budget
    budget_config = monthly_budget.config(s)
    budget = monthly_budget.view(s, budget_config) if budget_config['enabled'] else {'stopped': False, 'reason': None}
    item = {'pk': 'SYSTEM', 'sk': 'MIO_MONITOR', 'slot': slot, 'checkedAt': now.isoformat(),
        'intervalSeconds': 600, 'checkedBy': 'ミオ', 'apiCalled': False, 'personas': statuses,
        'personaCount': len(all_actors), 'followedCount': len(followed),
        'generation': {k: config.get(k) for k in ('enabled', 'dailyLimit')},
        'publicFeedsEnabled': feeds['enabled'],
        'budget': {'enabled': budget_config['enabled'], 'stopped': budget['stopped'], 'reason': budget['reason']},
        'pending': sorted(pending, key=lambda e: (e['publishedAt'], e['eventId']), reverse=True),
        'feedFailures': [f['id'] for f in feeds['sources'] if not f.get('disabled') and f['state'] != 'waitingKey' and (f['state'] != 'ok' or f['stale'])],
        'feedPaused': [{'id': f['id'], 'reason': f.get('pauseReason', '取得休止中')} for f in feeds['sources'] if f.get('disabled') or f['state'] == 'waitingKey'],
        'feedFailureDetails': [{k: f.get(k) for k in ('id', 'state', 'stale', 'lastAttemptAt', 'errorCode', 'lastErrorAt')} for f in feeds['sources'] if not f.get('disabled') and f['state'] != 'waitingKey' and (f['state'] != 'ok' or f['stale'])],
        'recentJobs': [{k: j[k] for k in ('state', 'personaId', 'createdAt', 'errorCode') if k in j} for j in jobs]}
    table.put_item(Item=item)
    return item


def pending(s, view, actors, now):
    eligible = {a['id'] for a in actors}
    normal_at = None
    checked_normal = False
    for event in view.get('pending', []):
        published = public_feeds.date(event.get('detectedAt') or event['publishedAt'])
        attempt = s.get('MONITOR_URGENT_ATTEMPT', event['eventId']) or {}
        if (event['personaId'] in eligible and published and
                timedelta(0) <= now - published <= timedelta(hours=2) and
                not s.get('MONITOR_URGENT_USED', event['eventId']) and
                int(attempt.get('attempts', 0)) < 2 and
                int(attempt.get('retryAfter', 0)) <= int(now.timestamp())):
            if int(attempt.get('attempts', 0)) > 0 and not 2 <= now.astimezone(JST).hour < 8:
                if not checked_normal:
                    normal_at = public_feeds.date((s.get('SYSTEM', 'NORMAL_ROTATION') or {}).get('updatedAt', ''))
                    checked_normal = True
                # 初回は優先するが、日中の再試行だけで通常担当を塞がない。
                last_attempt = int(attempt.get('retryAfter', 0)) - 1800
                if not normal_at or int(normal_at.timestamp()) <= last_attempt:
                    continue
            return event
    return None


def status(s, now):
    value = s.get('SYSTEM', 'MIO_MONITOR') or {}
    # 保存済みの古い集計も、現在の意図的な休止を取得失敗として返さない。
    paused = {f['id']: f.get('pauseReason', '取得休止中') for f in public_feeds.SOURCES if f.get('disabled')}
    value = {**value, 'feedFailures': [identity for identity in value.get('feedFailures', []) if identity not in paused],
        'feedPaused': [{'id': identity, 'reason': reason} for identity, reason in paused.items()],
        'feedFailureDetails': [f for f in value.get('feedFailureDetails', []) if f['id'] not in paused]}
    checked = public_feeds.date(value.get('checkedAt', ''))
    return {k: v for k, v in value.items() if k not in ('pk', 'sk', 'slot', 'pending')} | {
        'stale': not checked or (now - checked).total_seconds() > 1200,
        'urgentPending': sum(not s.get('MONITOR_URGENT_USED', e['eventId']) for e in value.get('pending', [])),
        'urgentCandidates': [{k: e[k] for k in ('personaId', 'publishedAt', 'source')}
                             for e in value.get('pending', []) if not s.get('MONITOR_URGENT_USED', e['eventId'])][:16],
        'notice': '10分ごとの状態確認と投稿は別です。公式共有配信の新規重大情報のみ例外候補にします。'
                  'feedPausedは意図的な取得休止であり、取得失敗や緊急監視の未接続とは別です。'
                  '未接続分野・取得失敗・予算停止・配信遅延があり、即時通知や避難判断の代替にはなりません。'}


def request_check(s):
    import boto3
    import json
    response = boto3.client('lambda').invoke(FunctionName=s.os.environ['WORKSPACE_WORKER_NAME'],
        InvocationType='Event', Payload=json.dumps({'kind': 'monitor-check', 'scheduledAt': s.stamp()}).encode())
    return {'state': 'queued' if response['StatusCode'] == 202 else 'not_queued',
            'notice': '状態確認を依頼しました。同じ10分枠では重ねて取得せず、投稿や設定変更は行いません。'}


def commit(actor_id, now, urgent=None):
    if actor_id not in DAILY_PERSONAS:
        return []
    item = ({'pk': 'MONITOR_URGENT_USED', 'sk': urgent['eventId']} if urgent else
            {'pk': 'PERSONA_DAILY', 'sk': day_key(actor_id, now)})
    return [{'Put': {'Item': {**item, 'createdAt': now.isoformat(),
        'expiresAt': int(now.timestamp()) + 7 * 86400}, 'ConditionExpression': 'attribute_not_exists(pk)'}}]


def reserve(urgent, now):
    if not urgent:
        return []
    epoch = int(now.timestamp())
    return [{'Update': {'Key': {'pk': 'MONITOR_URGENT_ATTEMPT', 'sk': urgent['eventId']},
        'UpdateExpression': 'SET retryAfter = :retry, expiresAt = :expiry ADD attempts :one',
        'ConditionExpression': '(attribute_not_exists(pk) OR retryAfter <= :now) AND (attribute_not_exists(attempts) OR attempts < :max)',
        'ExpressionAttributeValues': {':now': epoch, ':retry': epoch + 1800, ':expiry': epoch + 86400, ':one': 1, ':max': 2}}}]
