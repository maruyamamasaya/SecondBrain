"""所有者管理経路用の読取り投影。本文・archive・Secretsは取得しない。"""
from datetime import datetime
import daily_persona_digest as digest


def collect(s, day, public_candidates=(), max_pages=20):
    start, end = digest.day_window(day)
    table = s.services()[0]
    personas, cursor = [], None
    for _ in range(max_pages):
        args = dict(KeyConditionExpression='pk = :pk', ExpressionAttributeValues={':pk':'PERSONAS'},
                    ProjectionExpression='id, #n, enabled', ExpressionAttributeNames={'#n':'name'},
                    ConsistentRead=True, Limit=100)
        if cursor: args['ExclusiveStartKey'] = cursor
        try:
            page = table.query(**args)
        except Exception:
            return {'day':day, 'timezone':'Asia/Tokyo', 'personas':[], 'recommendations':[],
                    'catalogComplete':False, 'recommendationShortfall':3}
        personas.extend(page.get('Items', [])); cursor = page.get('LastEvaluatedKey')
        if not cursor: break
    catalog_complete = not cursor
    actors = [{'id': p['id'], 'name': p.get('name','名称未取得')} for p in personas if p.get('id')]
    ids = {p['id'] for p in actors}
    latest, posts, cursor, complete, read_error = {}, [], None, False, False
    # 最新から期間を取得し、その後も最終投稿時刻を探す。上限到達は未取得扱い。
    try:
        for _ in range(max_pages):
            args = dict(KeyConditionExpression='pk = :pk AND sk < :end',
                        ExpressionAttributeValues={':pk':'POSTS', ':end':end.astimezone(digest.timezone.utc).isoformat(timespec='microseconds')},
                        ProjectionExpression='id, personaId, createdAt, testRun, deleted, visibility',
                        ConsistentRead=True, ScanIndexForward=False, Limit=100)
            if cursor: args['ExclusiveStartKey'] = cursor
            page = table.query(**args)
            for row in page.get('Items', []):
                actor = row.get('personaId')
                if actor not in ids or row.get('deleted') or row.get('testRun') or row.get('visibility') in ('private','draft'):
                    continue
                created = datetime.fromisoformat(row['createdAt'].replace('Z','+00:00'))
                if created.tzinfo is None: raise ValueError('invalid time')
                if created >= end: continue
                if not row.get('id'): raise ValueError('missing id')
                normalized = created.astimezone(digest.timezone.utc).isoformat()
                latest[actor] = max(latest.get(actor, normalized), normalized)
                if created < start: complete = True
                else: posts.append({**row, 'committed':True,'public':True,'kind':'post'})
            cursor = page.get('LastEvaluatedKey')
            if not cursor:
                complete = True; break
            if complete and ids <= latest.keys(): break
    except Exception:
        # 部分取得を0件や古い確定時刻へ変換しない。例外本文は出力しない。
        read_error = True; complete = False; latest = {}
    # 候補は公開選別済みの投影のみ。本文・sourcesから生成/抽出しない。
    candidates = {p.get('id'):p for p in public_candidates if p.get('public') is True}
    for post in posts:
        candidate = candidates.get(post['id'], {})
        post.update({key:candidate.get(key) for key in ('publicTitle','publicDescription')})
    result = digest.build(day, actors, posts, ids if complete else set())
    result['catalogComplete'] = catalog_complete
    result['recommendationShortfall'] = 3 - len(result['recommendations'])
    try:
        settings = s.get('SYSTEM','SETTINGS') or s.DEFAULT_SETTINGS
        globally_paused = settings.get('enabled') is False
        for source, row in zip([p for p in personas if p.get('id')], result['personas']):
            follow = s.get('PERSONA_FOLLOWS', source['id'])
            row['operationStatus'] = ('paused' if globally_paused or source.get('enabled') is False
                                      else 'not_followed' if not follow or follow.get('following') is not True else 'enabled')
    except Exception:
        for row in result['personas']: row['operationStatus'] = 'unknown'
    for actor, row in zip(actors,result['personas']):
        row['lastConfirmedPostAt'] = latest.get(actor['id'])
        row['lastPostStatus'] = 'unavailable' if read_error else 'known' if actor['id'] in latest else 'none' if not cursor else 'unavailable'
    return result
