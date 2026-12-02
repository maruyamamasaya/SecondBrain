"""保存済み成果物の使用量。請求額や未保存のAPI試行数とは区別する。"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from domain import Invalid, JST
import token_pricing


def tokens(value):
    if not isinstance(value, dict):
        return None
    values = [value.get('input_tokens'), value.get('output_tokens')]
    if any(isinstance(v, bool) or not isinstance(v, (int, Decimal)) or v < 0 or int(v) != v for v in values):
        return None
    return tuple(int(v) for v in values)


def summary(s, period, now=None, budget_seed=False):
    now = now or datetime.now(timezone.utc)
    local = now.astimezone(JST)
    if period == 'month':
        start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    elif period in ('7', '30'):
        start = (local - timedelta(days=int(period)-1)).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        raise Invalid('集計期間を確認してください')
    start_utc, end_utc = start.astimezone(timezone.utc).isoformat(timespec='microseconds'), now.astimezone(timezone.utc).isoformat(timespec='microseconds')
    rows = {p['id']: {'personaId': p['id'], 'personaName': p['name']} for p in s.catalog('PERSONAS')}
    fields = ('generations', 'posts', 'articles', 'images', 'inputTokens', 'outputTokens', 'searchInputTokens', 'searchOutputTokens', 'recorded', 'missing', 'searches', 'searchMissing')
    coverage = []
    image_lookups = 0
    image_lookups_truncated = False
    for pk in ('POSTS', 'ARTICLES'):
        cursor, count, oldest = None, 0, None
        for _ in range(10):
            args = {'KeyConditionExpression': 'pk = :pk AND sk BETWEEN :start AND :end',
                    'ExpressionAttributeValues': {':pk': pk, ':start': start_utc, ':end': end_utc + '#\uffff'},
                    'ProjectionExpression': 'personaId, personaName, createdAt, #u, images, headerImage, #m, id, imageUsage, imageGeneration, imageState, budgetMetered',
                    'ExpressionAttributeNames': {'#u': 'usage', '#m': 'model'}, 'ScanIndexForward': False, 'Limit': 100,
                    'ConsistentRead': True}
            if cursor:
                args['ExclusiveStartKey'] = cursor
            result = s.services()[0].query(**args)
            for item in result.get('Items', []):
                if budget_seed and item.get('budgetMetered'):
                    continue
                at = item.get('createdAt', '')
                # sk境界だけでなく記録日時も照合し、未来の記録は含めない。
                if not start_utc <= at <= end_utc:
                    continue
                count += 1
                oldest = min(oldest, at) if oldest else at
                identity = item.get('personaId') or 'unknown'
                row = rows.setdefault(identity, {'personaId': identity, 'personaName': item.get('personaName') or '人物不明'})
                for field in fields:
                    row.setdefault(field, 0)
                row['generations'] += 1
                row['posts' if pk == 'POSTS' else 'articles'] += 1
                row['images'] += len(item.get('images') or []) if pk == 'POSTS' else int(bool(item.get('headerImage')))
                usage = item.get('usage')
                pair = tokens(usage)
                parts = row.setdefault('costBreakdown', {k: token_pricing.empty() for k in ('body', 'images', 'search')})
                token_pricing.add(parts['body'], item.get('model'), usage, pair)
                row['recorded' if pair is not None else 'missing'] += 1
                if pair is not None:
                    row['inputTokens'] += pair[0]
                    row['outputTokens'] += pair[1]
                search = usage.get('externalSearch') if isinstance(usage, dict) else None
                if search is not None:
                    row['searches'] += 1
                    pair = tokens(search)
                    token_pricing.add(parts['search'], search.get('model', item.get('model')) if isinstance(search, dict) else item.get('model'), search, pair)
                    token_pricing.web_search(parts['search'], search)
                    row['searchMissing' if pair is None else 'searchInputTokens'] += 1 if pair is None else pair[0]
                    if pair is not None:
                        row['searchOutputTokens'] += pair[1]
                if item.get('images') or item.get('headerImage') or item.get('imageState') == 'failed':
                    generation = item.get('imageGeneration') or {}
                    if not generation and item.get('imageUsage'):
                        # 旧WorkerはFlare固定・JPEG一括生成。推定で補うことを画面へ伝える。
                        generation = {'model': token_pricing.IMAGE_MODEL, 'usage': item['imageUsage'], 'legacyAssumed': True}
                    if not generation and item.get('id') and image_lookups < 100:
                        image_lookups += 1
                        media_record = s.get('POST_MEDIA', item['id']) or {}
                        batch = (media_record.get('images') or [{}])[0]
                        generation = batch.get('generation') or ({'model': token_pricing.IMAGE_MODEL, 'usage': batch['usage'], 'legacyAssumed': True} if batch.get('usage') else {})
                    elif not generation and item.get('id') and image_lookups >= 100:
                        image_lookups_truncated = True
                    # 同じバッチのusageが各画像に重複保存されていても1回だけ加算する。
                    image_part = token_pricing.empty()
                    token_pricing.image(image_part, generation)
                    parts['images']['legacyAssumed'] = parts['images'].get('legacyAssumed', 0) + image_part.get('legacyAssumed', 0)
                    merged = token_pricing.combine((parts['images'], image_part))
                    merged['legacyAssumed'] = parts['images']['legacyAssumed']
                    parts['images'] = merged
            cursor = result.get('LastEvaluatedKey')
            if not cursor:
                break
        coverage.append({'kind': pk, 'count': count, 'truncated': bool(cursor), 'oldestAt': oldest})
    for row in rows.values():
        parts = row.setdefault('costBreakdown', {k: token_pricing.empty() for k in ('body', 'images', 'search')})
        row['estimate'] = token_pricing.finish(token_pricing.combine(parts.values()))
        row['costBreakdown'] = {k: token_pricing.finish(v) for k, v in parts.items()}
        for field in fields:
            row.setdefault(field, 0)
    return {'period': period, 'startAt': start_utc, 'endAt': end_utc, 'checkedAt': now.isoformat(),
            'coverage': coverage, 'pricing': token_pricing.metadata(), 'imageLookupsTruncated': image_lookups_truncated, 'items': sorted(rows.values(), key=lambda r: (-r['generations'], r['personaName']))}
