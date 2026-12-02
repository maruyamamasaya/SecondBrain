"""Webで始めた投稿・会話の追加専用ストア。既存POSTSと端末原本には書き込まない。"""
import hashlib
import json
import uuid
from domain import Invalid, DEFAULT_SETTINGS, PERSONA_EXPRESSION_GUIDANCE

HUMAN_ID = '00000000-0000-0000-0000-000000000001'
FIELDS = ('id', 'threadId', 'parentId', 'role', 'personaId', 'body', 'createdAt', 'model', 'sequence')


def uid(value):
    if not isinstance(value, str):
        raise Invalid('投稿のIDを確認してください')
    try:
        return str(uuid.UUID(value))
    except ValueError:
        raise Invalid('投稿のIDを確認してください') from None


def visible(item):
    return {k: item[k] for k in FIELDS if k in item}


def post(s, identity):
    return s.get('WORKSPACE_POST', identity)


def query(s, partition, after=None, before=None, limit=50):
    args = {'KeyConditionExpression': 'pk = :p', 'ExpressionAttributeValues': {':p': partition},
            'ConsistentRead': True, 'Limit': limit, 'ScanIndexForward': after is not None}
    cursor = after if after is not None else before
    if cursor is not None:
        if not isinstance(cursor, str) or not cursor.isascii() or not cursor.isdigit() or len(cursor) > 20:
            raise Invalid('投稿の取得位置が不正です')
        args['KeyConditionExpression'] += ' AND sk ' + ('>' if after is not None else '<') + ' :cursor'
        args['ExpressionAttributeValues'][':cursor'] = cursor.zfill(20)
    result = s.services()[0].query(**args)
    items = result.get('Items', [])
    return {'items': [visible(i) for i in items], 'after': items[-1]['sk'] if items else (after or '0'),
            'before': items[-1]['sk'] if items else before, 'hasMore': bool(result.get('LastEvaluatedKey'))}


def append(s, item, extra):
    # sequenceの確定と本文の公開を同じtransactionにする。遅延commitによる読み飛ばしを防ぐ。
    for _ in range(6):
        counter = s.get('SYSTEM', 'WORKSPACE_SEQUENCE') or {}
        old = int(counter.get('value', 0))
        sequence = str(old + 1).zfill(20)
        record = {**item, 'sequence': sequence}
        update = {'Key': {'pk': 'SYSTEM', 'sk': 'WORKSPACE_SEQUENCE'}, 'UpdateExpression': 'SET #v = :next',
                  'ConditionExpression': '#v = :old' if counter else 'attribute_not_exists(pk)',
                  'ExpressionAttributeNames': {'#v': 'value'}, 'ExpressionAttributeValues': {':next': old + 1}}
        if counter:
            update['ExpressionAttributeValues'][':old'] = old
        writes = [{'Update': update}]
        for partition, key in [('WORKSPACE_POST', item['id']), ('WORKSPACE_POSTS', sequence), ('WORKSPACE_THREAD#' + item['threadId'], sequence)]:
            writes.append({'Put': {'Item': {**record, 'pk': partition, 'sk': key}, 'ConditionExpression': 'attribute_not_exists(pk)'}})
        try:
            s.transaction(writes + extra)
            return record
        except Exception as exc:
            if getattr(exc, 'response', {}).get('Error', {}).get('Code') != 'TransactionCanceledException':
                raise
            if post(s, item['id']):
                raise
    raise Invalid('別の投稿と競合しました。同じ内容で再送してください')


def job_view(s, identity):
    job = s.get('WORKSPACE_JOBS', identity)
    if not job:
        return None
    state = job['state']
    if state in ('queued', 'running') and int(job['deadline']) < int(s.datetime.now(s.timezone.utc).timestamp()):
        state = 'unconfirmed'
    return {'state': state, 'messageId': identity, 'replyId': job.get('replyId'), 'error': job.get('error')}


def dispatch(s, identity):
    import boto3
    try:
        boto3.client('lambda').invoke(FunctionName=s.os.environ['WORKSPACE_WORKER_NAME'], InvocationType='Event',
            Payload=json.dumps({'kind': 'workspace-reply', 'messageId': identity, 'profileId': getattr(s, 'profile_id', None)}).encode())
    except Exception:
        # 投稿は確定済み。queuedの再送は安全に再配信できるが、生成開始後は再生成しない。
        return False
    return True


def create(s, value):
    if not isinstance(value, dict) or set(value) - {'id', 'body', 'personaId', 'parentId'}:
        raise Invalid('投稿の入力項目を確認してください')
    identity = uid(value.get('id'))
    body = value.get('body')
    if not isinstance(body, str) or not body.strip() or len(body.strip()) > 140 or len(body.encode('utf-8')) > 6000:
        raise Invalid('投稿は空白を除いて1〜140文字で入力してください')
    parent_id = uid(value['parentId']) if value.get('parentId') else None
    actor_id = uid(value['personaId']) if value.get('personaId') else None
    normalized = {'body': body.strip(), 'parentId': parent_id, 'personaId': actor_id}
    fingerprint = hashlib.sha256(json.dumps(normalized, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    current = post(s, identity)
    if current:
        if current.get('fingerprint') != fingerprint:
            raise Invalid('同じ投稿IDを別の内容には使えません')
        job = job_view(s, identity)
        if job and job['state'] == 'queued':
            dispatch(s, identity)
        return {'post': visible(current), 'job': job}
    parent = post(s, parent_id) if parent_id else None
    if parent_id and not parent:
        raise Invalid('返信先の共有投稿が見つかりません')
    thread_id = parent['threadId'] if parent else identity
    header = s.get('WORKSPACE_THREADS', thread_id) if parent else None
    if parent:
        if not header or header['lastId'] != parent_id or header.get('pending'):
            raise Invalid('会話が更新されたか返信待ちです。会話を読み直してください')
        if actor_id != header.get('personaId'):
            raise Invalid('会話のAIは変更できません')
    if actor_id:
        actor = s.get('PERSONAS', actor_id)
        if not actor or actor_id == HUMAN_ID:
            raise Invalid('会話するAIを選んでください')
    now = s.datetime.now(s.timezone.utc)
    item = {'id': identity, 'threadId': thread_id, 'parentId': parent_id, 'role': 'human', 'personaId': HUMAN_ID,
            'body': body.strip(), 'createdAt': s.stamp(), 'model': '', 'fingerprint': fingerprint}
    new_header = {'pk': 'WORKSPACE_THREADS', 'sk': thread_id, 'lastId': identity, 'personaId': actor_id, 'pending': bool(actor_id)}
    head_write = {'Item': new_header, 'ConditionExpression': 'lastId = :parent AND pending = :no' if header else 'attribute_not_exists(pk)'}
    if header:
        head_write['ExpressionAttributeValues'] = {':parent': parent_id, ':no': False}
    extra = [{'Put': head_write}]
    if actor_id:
        extra.append({'Put': {'Item': {'pk': 'WORKSPACE_JOBS', 'sk': identity, 'state': 'queued', 'personaId': actor_id,
            'threadId': thread_id, 'deadline': int(now.timestamp()) + 600, 'createdAt': s.stamp()}, 'ConditionExpression': 'attribute_not_exists(pk)'}})
    record = append(s, item, extra)
    if actor_id:
        dispatch(s, identity)
    return {'post': visible(record), 'job': job_view(s, identity)}


def route(s, method, path, event):
    import user_profiles
    s = user_profiles.scope(s, event)
    params = event.get('queryStringParameters') or {}
    if path == '/v1/workspace/posts':
        if method == 'GET':
            return query(s, 'WORKSPACE_POSTS', params.get('after'), params.get('before'))
        if method == 'POST':
            return create(s, s.body(event))
    if path.startswith('/v1/workspace/threads/') and method == 'GET':
        identity = uid(path.rsplit('/', 1)[-1])
        header = s.get('WORKSPACE_THREADS', identity)
        if not header:
            raise Invalid('会話がありません')
        page = query(s, 'WORKSPACE_THREAD#' + identity, before=params.get('before'), limit=30)
        return {**page, 'items': list(reversed(page['items'])), 'personaId': header.get('personaId'),
                'lastId': header['lastId'], 'pending': header['pending'], 'job': job_view(s, header['lastId'])}
    if path.startswith('/v1/workspace/jobs/') and method == 'GET':
        return {'job': job_view(s, uid(path.rsplit('/', 1)[-1]))}
    raise PermissionError('この共有投稿の操作には対応していません')


def worker(s, event):
    if event.get('profileId'):
        import user_profiles
        profile = s.get('USER_PROFILES', event['profileId'])
        if not profile:
            return {'state': 'profile_missing'}
        s = user_profiles.Scope(s, profile)
    identity = uid(event.get('messageId'))
    job = s.get('WORKSPACE_JOBS', identity)
    if not job or job['state'] != 'queued':
        return {'state': 'duplicate'}
    table = s.services()[0]
    now = s.datetime.now(s.timezone.utc)
    owner = 'workspace-' + identity
    try:
        s.transaction([{'Update': {'Key': {'pk': 'WORKSPACE_JOBS', 'sk': identity},
            'UpdateExpression': 'SET #s = :running', 'ConditionExpression': '#s = :queued AND deadline > :now',
            'ExpressionAttributeNames': {'#s': 'state'}, 'ExpressionAttributeValues': {':running': 'running', ':queued': 'queued', ':now': int(now.timestamp())}}},
            {'Update': {'Key': {'pk': 'SYSTEM', 'sk': 'WORKER_LEASE'}, 'UpdateExpression': 'SET leaseUntil = :until, leaseOwner = :owner',
            'ConditionExpression': 'attribute_not_exists(leaseUntil) OR leaseUntil < :now',
            'ExpressionAttributeValues': {':until': int(now.timestamp()) + 300, ':owner': owner, ':now': int(now.timestamp())}}},
            {'Update': {'Key': {'pk': 'WORKSPACE_DAILY', 'sk': now.astimezone(s.JST).strftime('%Y-%m-%d')},
             'UpdateExpression': 'ADD attempts :one', 'ConditionExpression': 'attribute_not_exists(attempts) OR attempts < :limit',
             'ExpressionAttributeValues': {':one': 1, ':limit': 200}}}])
    except Exception as exc:
        if getattr(exc, 'response', {}).get('Error', {}).get('Code') != 'TransactionCanceledException':
            raise
        # 他の生成が使用中なら課金せず終了。イベントの重複でrunningを上書きしない。
        daily = s.get('WORKSPACE_DAILY', now.astimezone(s.JST).strftime('%Y-%m-%d')) or {}
        reason = 'daily_limit' if int(daily.get('attempts', 0)) >= 200 else 'busy_or_expired'
        fail(s, job, reason, expected='queued')
        return {'state': reason}
    try:
        actor = s.get('PERSONAS', job['personaId'])
        if not actor:
            raise Invalid('persona_missing')
        config = s.get('SYSTEM', 'SETTINGS') or DEFAULT_SETTINGS
        s.allowed_model(config['model'])
        # 手動の会話は自動投稿ON/OFFやフォロー状態とは独立。ただし既存月額予算は共用。
        s._generation_budget = s.monthly_budget.Tracker(s, owner)
        s._generation_budget.check()
        history = query(s, 'WORKSPACE_THREAD#' + job['threadId'], limit=20)['items']
        history.reverse()
        messages = [{'role': 'assistant' if p['role'] == 'ai' else 'user', 'content': p['body']} for p in history]
        instruction = ('あなたはSecondBrainのAI「' + actor['name'] + '」。日本語で本人との会話に答えてください。'
            '最大4000文字。資料や記憶を参照したと偽らないでください。\n' + actor['instructions'] + '\n' + PERSONA_EXPRESSION_GUIDANCE)
        archive = json.loads(actor.get('archive') or '{}')
        live_search = archive.get('configuration', {}).get('liveInformationSearch') is True
        if live_search:
            if not actor.get('externalSearchEnabled'):
                raise Invalid('fresh_search_disabled')
            instruction += ('\n現在の日本日時: ' + now.astimezone(s.JST).strftime('%Y-%m-%d %H:%M %Z') +
                '。「今日」はこの日本日付です。必ず今回のWeb検索で公式情報を確認し、過去の知識から現在の開催・公開・提供状況を補わない。'
                '担当分野と質問に応じて会期・会場・公開日・対象地域などの必要な条件と確認日時を簡潔に示す。'
                '発表日と開催日、所蔵と展示中、開催中と開催予定を区別する。未発表や確認できない項目は補わず省く。質問への回答に必要な場合だけ、分かる範囲を自然な言葉で簡潔に答える。')
        payload = {'model': config['model'], 'store': False, 'instructions': instruction, 'input': messages,
                   'reasoning': {'effort': 'low'}, 'max_output_tokens': 4096}
        if live_search:
            source = s.source_settings({}, actor)
            tool = {'type': 'web_search', 'search_context_size': 'low'}
            if source['externalSearchDomains']:
                tool['filters'] = {'allowed_domains': source['externalSearchDomains']}
            payload.update(tools=[tool], tool_choice={'type': 'web_search'}, max_tool_calls=1)
        # 既存本番domainにも依存せず、構造化会話の全入力と実際のJSON表現を検証。
        if len(instruction) + sum(len(p['content']) for p in messages) > 128_000 or len(json.dumps(payload).encode('utf-8')) > 512_000:
            raise Invalid('input_budget_exceeded')
        if actor.get('externalSearchMode') == 'youtube':
            if not actor.get('externalSearchEnabled'):
                raise Invalid('fresh_search_disabled')
            # 手動のおすすめ取得は投稿済みでも表示可。質問文から設定を書き換えない。
            sources = s.youtube_discovery.discover(actor, now, request=s.request_openai, model=config['model'], table=s.services()[0])
            text = s.youtube_discovery.body(sources) or '条件に合う公開24時間以内の動画は確認できませんでした。'
            data = {'usage': {}}
        else:
            import mio_agent
            data = mio_agent.respond(s, actor, payload) if mio_agent.enabled(actor) else s.request_openai(payload)
            text = ''.join(part.get('text', '') for item in data.get('output', []) if item.get('type') == 'message'
                           for part in item.get('content', []) if part.get('type') == 'output_text').strip()
            if not text or len(text) > 4000:
                raise Invalid('invalid_reply')
            if live_search or mio_agent.enabled(actor):
                sources = data.get('_sources', []) if mio_agent.enabled(actor) else s.search_references(data, now, source['externalSearchDomains'])
                if sources:
                    citation = '\n\n確認元：\n' + '\n'.join(p['url'] for p in sources)
                    text = text[:4000-len(citation)] + citation
        reply_id = str(uuid.uuid5(uuid.UUID(identity), 'secondbrain-workspace-reply'))
        reply = {'id': reply_id, 'threadId': job['threadId'], 'parentId': identity, 'role': 'ai', 'personaId': job['personaId'],
                 'body': text, 'createdAt': s.stamp(), 'model': config['model'], 'usage': data.get('usage', {})}
        append(s, reply, [{'Update': {'Key': {'pk': 'WORKSPACE_THREADS', 'sk': job['threadId']},
            'UpdateExpression': 'SET lastId = :reply, pending = :no', 'ConditionExpression': 'lastId = :parent AND pending = :yes',
            'ExpressionAttributeValues': {':reply': reply_id, ':parent': identity, ':no': False, ':yes': True}}},
            {'Update': {'Key': {'pk': 'WORKSPACE_JOBS', 'sk': identity}, 'UpdateExpression': 'SET #s = :done, replyId = :reply',
            'ConditionExpression': '#s = :running', 'ExpressionAttributeNames': {'#s': 'state'},
            'ExpressionAttributeValues': {':done': 'completed', ':reply': reply_id, ':running': 'running'}}}])
        return {'state': 'completed'}
    except Exception as exc:
        error = 'budget_stopped' if isinstance(exc, s.monthly_budget.BudgetStopped) else 'generation_failed'
        fail(s, job, error, expected='running')
        return {'state': 'failed'}
    finally:
        s._generation_budget = None
        try:
            table.update_item(Key={'pk': 'SYSTEM', 'sk': 'WORKER_LEASE'}, UpdateExpression='SET leaseUntil = :zero REMOVE leaseOwner',
                ConditionExpression='leaseOwner = :o', ExpressionAttributeValues={':zero': 0, ':o': owner})
        except Exception:
            pass


def fail(s, job, error, expected):
    try:
        s.transaction([{'Update': {'Key': {'pk': 'WORKSPACE_JOBS', 'sk': job['sk']}, 'UpdateExpression': 'SET #s = :failed, #e = :error',
            'ConditionExpression': '#s = :expected', 'ExpressionAttributeNames': {'#s': 'state', '#e': 'error'},
            'ExpressionAttributeValues': {':failed': 'failed', ':expected': expected, ':error': error}}},
            {'Update': {'Key': {'pk': 'WORKSPACE_THREADS', 'sk': job['threadId']}, 'UpdateExpression': 'SET pending = :no',
            'ConditionExpression': 'lastId = :id', 'ExpressionAttributeValues': {':no': False, ':id': job['sk']}}}])
    except Exception:
        pass  # 書込不能時は未確認のまま保持。自動で再課金しない。
