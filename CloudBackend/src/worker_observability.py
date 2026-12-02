"""自動投稿の停止位置をCloudWatchで追う。本文・入力・例外messageは記録しない。"""
import json
import re
import time
import traceback
from datetime import datetime, timezone
from pathlib import PurePath

AWS_CODES = {'AccessDenied', 'AccessDeniedException', 'ConditionalCheckFailedException',
    'TransactionCanceledException', 'TransactionConflictException', 'ValidationException',
    'ProvisionedThroughputExceededException', 'ThrottlingException', 'InternalServerError',
    'ResourceNotFoundException', 'RequestLimitExceeded', 'None', 'ConditionalCheckFailed',
    'TransactionConflict', 'ProvisionedThroughputExceeded', 'ThrottlingError', 'ValidationError'}
PARTITIONS = {'JOBS', 'DAILY', 'BLOG_DAILY', 'SYSTEM', 'POSTS', 'PERSONAS', 'PERSONA_FOLLOWS',
    'PERSONA_HISTORY', 'POST_MEDIA', 'DEDUPE', 'DOCUMENTS', 'NEWS_USED', 'NEWS_CACHE',
    'DOMAIN_REPORT_PENDING', 'DOMAIN_ACTIVE', 'DOMAIN_TOPIC_OWNER', 'DOMAIN_TASKS',
    'DOMAIN_EVENTS', 'DOMAIN_AUDIT', 'DOMAIN_RESULTS', 'DOMAIN_REPORTS', 'DOMAIN_COUNT',
    'DOMAIN_HOURLY_REPORT', 'DOMAIN_REPORT_CLAIM', 'DOMAIN_STANDING', 'DOMAIN_ACTIVITY',
    'DOMAIN_REGULAR_RESULT', 'DOMAIN_PERSONA_STATUS', 'PERSONA_DAILY', 'MONITOR_URGENT_USED',
    'YOUTUBE_USED', 'KNOWLEDGE_DISCOVERY_USED'}
KINDS = {'post', 'daily-blog', 'weekly-news', 'news', 'public-feeds', 'workspace-reply', 'image-test', 'monitor-check'}


def emit(event, **fields):
    try:
        print(json.dumps({'event': event, 'version': 1,
            'loggedAt': datetime.now(timezone.utc).isoformat(), **fields}, ensure_ascii=False))
    except Exception:
        # ログ障害を理由に生成・保存を再実行しない。
        pass


def failure(phase, exc, job_id=None, actions=None):
    response = getattr(exc, 'response', {})
    if not isinstance(response, dict):
        response = {}
    code = (response.get('Error') or {}).get('Code')
    frames = traceback.extract_tb(exc.__traceback__)[-6:]
    fields = {'phase': phase, 'errorType': type(exc).__name__,
        'frames': [{'file': PurePath(f.filename).name, 'function': f.name, 'line': f.lineno} for f in frames]}
    if job_id and re.fullmatch(r'[A-Za-z0-9:_-]{1,100}', job_id):
        fields['jobId'] = job_id
    if code:
        fields['awsErrorCode'] = code if code in AWS_CODES else 'other'
    status = (response.get('ResponseMetadata') or {}).get('HTTPStatusCode')
    if isinstance(status, int):
        fields['httpStatus'] = status
    if actions is not None:
        reasons = response.get('CancellationReasons') or []
        operations = []
        for index, action in enumerate(actions):
            kind, spec = next(iter(action.items()))
            pk = (spec.get('Item') or spec.get('Key') or {}).get('pk', '')
            partition = pk.split('#')[0] if isinstance(pk, str) else ''
            operation = {'index': index, 'operation': kind if kind in {'Put', 'Update', 'Delete', 'ConditionCheck'} else 'other',
                'partition': partition if partition in PARTITIONS else 'other'}
            if index < len(reasons):
                reason = reasons[index].get('Code')
                operation['cancellationCode'] = reason if reason in AWS_CODES else 'other'
            operations.append(operation)
        fields['operations'] = operations
    emit('worker_failure', **fields)


def observe(event, context, action):
    started = time.monotonic()
    kind = event.get('kind') or 'post'
    fields = {'kind': kind if kind in KINDS else 'other'}
    scheduled = event.get('scheduledAt')
    if isinstance(scheduled, str):
        try:
            at = datetime.fromisoformat(scheduled.replace('Z', '+00:00'))
            if at.tzinfo:
                fields['scheduledAt'] = at.astimezone(timezone.utc).isoformat()
        except ValueError:
            pass
    request_id = getattr(context, 'aws_request_id', None)
    if isinstance(request_id, str) and re.fullmatch(r'[a-fA-F0-9-]{1,64}', request_id):
        fields['requestId'] = request_id
    emit('worker_started', **fields)
    result = None
    try:
        result = action()
        return result
    except Exception as exc:
        failure('worker_unhandled', exc)
        raise
    finally:
        state = result.get('state') if isinstance(result, dict) else None
        safe_state = state if isinstance(state, str) and re.fullmatch(r'[a-z_]{1,64}', state) else 'unhandled_error'
        emit('worker_completed', **fields, state=safe_state,
            coordinationHandled=isinstance(result, dict) and result.get('coordinationHandled', False) is True,
            elapsedMs=int((time.monotonic() - started) * 1000))
