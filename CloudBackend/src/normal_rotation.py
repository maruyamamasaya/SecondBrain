"""通常担当の順番を実行枠とは分離する。優先処理に取られた順番を失わない。"""


def choose(service, actors, due):
    cursor = service.get('SYSTEM', 'NORMAL_ROTATION') or {}
    last = cursor.get('lastPersonaId')
    if last:
        actor = next((a for a in actors if a['id'] > last), actors[0])
    else:
        actor = actors[(due - 1) % len(actors)]
    item = {'pk': 'SYSTEM', 'sk': 'NORMAL_ROTATION', 'lastPersonaId': actor['id'],
            'revision': int(cursor.get('revision', 0)) + 1, 'updatedAt': service.stamp()}
    spec = {'Item': item, 'ConditionExpression': 'revision = :previous' if cursor else 'attribute_not_exists(pk)'}
    if cursor:
        spec['ExpressionAttributeValues'] = {':previous': cursor['revision']}
    return actor, {'Put': spec}


def skip(service, action):
    """日次上限・人物休止でも順番を進める。試行枠や有料APIは消費しない。"""
    if not action:
        return True
    try:
        service.transaction([action])
        return True
    except Exception as exc:
        if getattr(exc, 'response', {}).get('Error', {}).get('Code') in ('TransactionCanceledException', 'ConditionalCheckFailedException'):
            return False
        raise
