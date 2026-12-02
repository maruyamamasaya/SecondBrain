"""端末原本のAIレターを所有者共通の受信箱へ複製する。生成・関心サマリーは扱わない。"""
import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit
from domain import Invalid

FIELDS = ('id', 'personaID', 'senderName', 'body', 'createdAt', 'readAt', 'matchReason', 'sourceURL')


def identity(value):
    try:
        return str(uuid.UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise Invalid('レターIDが不正です') from None


def timestamp(value):
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if not parsed.tzinfo or len(value) > 40:
            raise ValueError()
        return parsed.astimezone(timezone.utc).isoformat(timespec='milliseconds')
    except (ValueError, TypeError, AttributeError):
        raise Invalid('レターの日時が不正です') from None


def visible(item):
    return {k: item[k] for k in FIELDS if k in item}


def route(s, method, path, event):
    table = s.services()[0]
    if path == '/v1/letters' and method == 'GET':
        after = (event.get('queryStringParameters') or {}).get('after', '')
        if not isinstance(after, str) or len(after) > 100:
            raise Invalid('レターの取得位置が不正です')
        args = {'KeyConditionExpression': 'pk = :p', 'ExpressionAttributeValues': {':p': 'AI_LETTERS'},
                'Limit': 20, 'ScanIndexForward': False, 'ConsistentRead': True}
        if after:
            args['KeyConditionExpression'] += ' AND sk < :a'
            args['ExpressionAttributeValues'][':a'] = after
        page = table.query(**args)
        items = page.get('Items', [])
        return {'items': [visible(i) for i in items], 'after': items[-1]['sk'] if items else after,
                'hasMore': bool(page.get('LastEvaluatedKey'))}
    parts = path.split('/')
    if len(parts) not in (4, 5):
        raise Invalid('レターの操作が不正です')
    uid = identity(parts[3])
    if method != 'PUT' or (len(parts) == 5 and parts[4] != 'read'):
        raise Invalid('レターの操作が不正です')
    current = s.get('AI_LETTER', uid)
    if len(parts) == 5:
        if not current:
            raise Invalid('レターがありません')
        # 既読は単調に進める。再送・古い端末から未読へ戻さない。
        read_at = current.get('readAt') or s.stamp()
        s.transaction([{'Update': {'Key': {'pk': pk, 'sk': key},
            'UpdateExpression': 'SET readAt = if_not_exists(readAt, :r)',
            'ConditionExpression': 'attribute_exists(pk)', 'ExpressionAttributeValues': {':r': read_at}}}
            for pk, key in [('AI_LETTER', uid), ('AI_LETTERS', current['createdAt']+'#'+uid)]])
        return {'readAt': (s.get('AI_LETTER', uid) or current).get('readAt', read_at)}
    value = s.body(event)
    record = {'id': uid, 'personaID': identity(value.get('personaID')), 'createdAt': timestamp(value.get('createdAt'))}
    if s.get('ERASED_PERSONAS', record['personaID']):
        raise Invalid('削除済みAIのレターは保存できません')
    for field, maximum in [('senderName', 200), ('body', 4000), ('matchReason', 4000)]:
        text = value.get(field)
        if not isinstance(text, str) or not text.strip() or len(text) > maximum:
            raise Invalid('レターの本文・差出人・理由を確認してください')
        record[field] = text
    if value.get('sourceURL') is not None:
        url = value['sourceURL']
        if not isinstance(url, str) or len(url) > 4000:
            raise Invalid('ニュースURLが不正です')
        parsed = urlsplit(url)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
            raise Invalid('ニュースURLが不正です')
        record['sourceURL'] = url
    read_at = timestamp(value['readAt']) if value.get('readAt') else None
    if current:
        if any(current.get(k) != v for k, v in record.items()):
            raise Invalid('保存済みレターと内容が異なります')
        if read_at and not current.get('readAt'):
            return route(s, method, path+'/read', event)
        return {'readAt': current.get('readAt')}
    if read_at:
        record['readAt'] = read_at
    s.transaction([{'ConditionCheck': {'Key': {'pk': 'ERASED_PERSONAS', 'sk': record['personaID']},
        'ConditionExpression': 'attribute_not_exists(pk)'}}, *[{'Put': {'Item': {**record, 'pk': pk, 'sk': key},
        'ConditionExpression': 'attribute_not_exists(pk)'}} for pk, key in
        [('AI_LETTER', uid), ('AI_LETTERS', record['createdAt']+'#'+uid)]]])
    return {'readAt': read_at}
