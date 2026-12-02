"""所有者向け診断snapshot。本文や例外messageを含めず非公開S3へ保存する。"""
import json
from datetime import datetime, timezone
from decimal import Decimal

KEY = 'documents/operations/latest.json'


def collect(service):
    now = datetime.now(timezone.utc)
    jobs, cursor = [], None
    for _ in range(5):
        page, cursor = service.query('JOBS', limit=100, reverse=True, cursor=cursor)
        jobs.extend(page)
        if not cursor:
            break
    fields = ('id', 'state', 'createdAt', 'finishedAt', 'errorCode', 'personaId')
    failures = [{k: j[k] for k in fields if k in j} for j in jobs if j.get('state') == 'failed']
    failures.sort(key=lambda j: j.get('finishedAt', j.get('createdAt', '')), reverse=True)
    import costs
    cost = costs.snapshot(service.services()[0], '', now=now)
    return {'version': 1, 'checkedAt': now.isoformat(), 'failures': failures, 'historyCount': len(jobs), 'historyTruncated': bool(cursor),
        'historyOldestAt': min((j.get('createdAt', '') for j in jobs), default=None),
        'costs': cost, 'storageKey': KEY,
        'notice': '過去の失敗記録です。現在の障害や次の実行の成否は示しません。保存済み実行履歴から取得しています。'}


def save(service):
    value = collect(service)
    import os
    service.services()[1].put_object(Bucket=os.environ['DOCUMENT_BUCKET'], Key=KEY,
        Body=json.dumps(value, ensure_ascii=False, default=lambda v: int(v) if isinstance(v, Decimal) else str(v)).encode(),
        ContentType='application/json; charset=utf-8', CacheControl='no-store', ServerSideEncryption='AES256')
    return value
