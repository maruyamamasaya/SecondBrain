"""検索／本文の診断。生成本文・入力・秘密値は保存しない。出力上限到達時だけ2倍で1回再試行する。"""
import json
import re
import time
import uuid
from datetime import datetime, timezone
from domain import Invalid

SEARCH_OUTPUT_TOKENS = 4096
BODY_OUTPUT_TOKENS = 4096
LONG_BODY_OUTPUT_TOKENS = 6144
SKIP_REASONS = ('', 'no_new_topic', 'insufficient_sources', 'repeated_topic')
POST_FORMAT = {'type': 'json_schema', 'name': 'secondbrain_post', 'strict': True,
    'schema': {'type': 'object', 'properties': {'body': {'type': 'string'},
        'skipReason': {'type': 'string', 'enum': list(SKIP_REASONS)}},
        'required': ['body', 'skipReason'], 'additionalProperties': False}}


def object_format(name, properties):
    return {'type': 'json_schema', 'name': name, 'strict': True,
        'schema': {'type': 'object', 'properties': properties, 'required': list(properties), 'additionalProperties': False}}


BLOG_FORMAT = object_format('secondbrain_blog', {'title': {'type': 'string'},
    'sections': {'type': 'array', 'items': {'type': 'object', 'properties': {
        'heading': {'type': 'string'}, 'body': {'type': 'string'}},
        'required': ['heading', 'body'], 'additionalProperties': False}}})
WEEKLY_FORMAT = object_format('secondbrain_weekly', {'items': {'type': 'array', 'items': {
    'type': 'object', 'properties': {k: {'type': 'string'} for k in ('id', 'event', 'summary')},
    'required': ['id', 'event', 'summary'], 'additionalProperties': False}}})


class TransportError(Invalid):
    def __init__(self, code, http_status=None):
        super().__init__(code)
        self.code, self.http_status = code, http_status


def token_number(value):
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0 else None


class Trace:
    def __init__(self, s, payload, timeout, request_id=None, attempt=1, initial_limit=None):
        self.s, self.started = s, time.monotonic()
        budget = getattr(s, '_generation_budget', None)
        owner = getattr(budget, 'owner', None)
        stage = 'search' if any(t.get('type') == 'web_search' for t in payload.get('tools', [])) else 'body'
        if (payload.get('text', {}).get('format') or {}).get('name') == 'article_images':
            stage = 'image_selection'
        model = payload.get('model', '')
        at = datetime.now(timezone.utc)
        self.row = {'pk': 'AI_DIAGNOSTICS#' + (owner or 'unscoped'), 'sk': at.isoformat() + '#' + str(uuid.uuid4()),
            'jobId': owner or 'unscoped', 'stage': stage, 'model': model if re.fullmatch(r'[a-zA-Z0-9._-]{1,100}', model) else 'unknown',
            'createdAt': at.isoformat(), 'expiresAt': int(at.timestamp()) + 90 * 86400,
            'maxOutputTokens': payload.get('max_output_tokens', 0), 'timeoutSeconds': timeout,
            'outcome': 'running', 'usageAvailable': False, 'version': 2,
            'requestId': request_id or str(uuid.uuid4()), 'attempt': attempt,
            'initialMaxOutputTokens': initial_limit if initial_limit is not None else payload.get('max_output_tokens', 0)}
        self.persist = bool(owner)
        self.write()

    def write(self):
        # 診断保存障害で生成結果を失敗にせず、本文の再生成も誘発しない。
        if self.persist:
            try:
                self.s.services()[0].put_item(Item=dict(self.row))
            except Exception:
                print(json.dumps({'event': 'ai_diagnostic_write_failed', 'jobId': self.row['jobId'], 'stage': self.row['stage']}))
        print(json.dumps({'event': 'ai_generation_diagnostic', **self.row}, ensure_ascii=False))

    def finish(self, outcome, error=None, data=None, http_status=None):
        self.row.update(outcome=outcome, elapsedMs=int((time.monotonic() - self.started) * 1000),
                        finishedAt=datetime.now(timezone.utc).isoformat())
        if error:
            self.row['errorCode'] = error
            self.row['failureSource'] = ('output_limit' if error == 'ai_output_limit' else
                'validation' if error in ('ai_invalid_json', 'ai_invalid_shape', 'ai_invalid_skip_reason', 'ai_invalid_body', 'ai_empty_response') else
                'transport' if error in ('ai_timeout', 'ai_connection_error', 'ai_http_error', 'ai_invalid_response_json') else
                'budget' if error == 'budget_stopped' else 'provider' if error in ('ai_incomplete', 'ai_content_filter', 'ai_refusal') else 'application')
        if http_status is not None:
            self.row['httpStatus'] = http_status
        if data is not None:
            status = data.get('status')
            self.row['apiStatus'] = status if status in ('completed', 'failed', 'incomplete', 'cancelled', 'queued', 'in_progress') else 'unknown'
            reason = (data.get('incomplete_details') or {}).get('reason')
            if reason:
                self.row['incompleteReason'] = reason if reason in ('max_output_tokens', 'content_filter') else 'other'
            # API error.messageや任意のtype/codeには入力を含む可能性があるため保存しない。
            if data.get('error'):
                self.row['providerErrorPresent'] = True
                code = data['error'].get('code')
                self.row['providerErrorCode'] = code if code in ('server_error', 'rate_limit_exceeded', 'invalid_prompt', 'vector_store_timeout', 'invalid_image', 'invalid_request_error') else 'other'
            usage = data.get('usage') or {}
            self.row['usageAvailable'] = bool(usage)
            for key in ('input_tokens', 'output_tokens', 'total_tokens'):
                n = token_number(usage.get(key))
                if n is not None:
                    self.row[key] = n
            for key, detail, name in [('reasoning_tokens', 'output_tokens_details', 'reasoning_tokens'),
                                      ('cached_tokens', 'input_tokens_details', 'cached_tokens')]:
                n = token_number((usage.get(detail) or {}).get(name))
                if n is not None:
                    self.row[key] = n
        self.write()


class Response(dict):
    def __init__(self, data, trace):
        super().__init__(data)
        self.trace = trace


def request(s, payload, timeout):
    initial_limit = payload.get('max_output_tokens')
    request_id = str(uuid.uuid4())
    for attempt in (1, 2):
        current = dict(payload)
        if attempt == 2:
            current['max_output_tokens'] = initial_limit * 2
        try:
            return _attempt(s, current, timeout, request_id, attempt, initial_limit)
        except Invalid as exc:
            # APIが明示した出力上限だけ再試行。通信・形式・予算・精算失敗は再送しない。
            if (str(exc) != 'ai_output_limit' or attempt == 2 or
                    not isinstance(initial_limit, int) or isinstance(initial_limit, bool) or initial_limit <= 0):
                raise


def _attempt(s, payload, timeout, request_id, attempt, initial_limit):
    trace = Trace(s, payload, timeout, request_id, attempt, initial_limit)
    received = None
    def action():
        nonlocal received
        received = s._request_openai_response(payload, timeout)
        return received
    try:
        budget = getattr(s, '_generation_budget', None)
        data = budget.call(trace.row['stage'], payload['model'], action) if budget else action()
        if data.get('status') != 'completed':
            reason = (data.get('incomplete_details') or {}).get('reason')
            code = {'max_output_tokens': 'ai_output_limit', 'content_filter': 'ai_content_filter'}.get(reason, 'ai_incomplete')
            raise Invalid(code)
    except Exception as exc:
        code = getattr(exc, 'code', None)
        if code is None:
            value = str(exc)
            code = value if value in ('ai_output_limit', 'ai_content_filter', 'ai_incomplete') else (
                'budget_stopped' if isinstance(exc, s.monthly_budget.BudgetStopped) else 'internal_error')
        trace.finish('failed', code, received, getattr(exc, 'http_status', None) or (200 if received is not None else None))
        raise
    trace.finish('completed', data=data, http_status=200)
    # 内部参照のみ。プロバイダへ送り返さず、usageにも混ぜない。
    return Response(data, trace)


def validation_error(data, code):
    trace = getattr(data, 'trace', None)
    if trace:
        trace.finish('failed', code)


def post_payload(model, instruction, prompt):
    return {'model': model, 'store': False,
        'instructions': instruction + '\n出力は指定のJSON形式に従う。投稿する場合skipReasonは空文字、見送る場合bodyは空文字とする。',
        'input': prompt, 'reasoning': {'effort': 'low'},
        'max_output_tokens': LONG_BODY_OUTPUT_TOKENS if '400〜1200' in instruction else BODY_OUTPUT_TOKENS,
        'text': {'format': POST_FORMAT}}


def parse_post(data, parse_generated):
    raw = ''.join(p.get('text', '') for item in data.get('output', []) if item.get('type') == 'message'
                  for p in item.get('content', []) if p.get('type') == 'output_text')
    code = None
    if any(p.get('type') == 'refusal' for item in data.get('output', []) if item.get('type') == 'message' for p in item.get('content', [])):
        code = 'ai_refusal'
    elif not raw.strip():
        code = 'ai_empty_response'
    else:
        try:
            value = json.loads(raw)
        except (ValueError, TypeError):
            code = 'ai_invalid_json'
        else:
            if not isinstance(value, dict) or not isinstance(value.get('body'), str):
                code = 'ai_invalid_shape'
            elif value.get('skipReason', '') not in SKIP_REASONS or (value['body'].strip() and value.get('skipReason')):
                code = 'ai_invalid_skip_reason'
    if code:
        validation_error(data, code)
        raise Invalid(code)
    try:
        body = parse_generated(raw)
    except Invalid:
        validation_error(data, 'ai_invalid_body')
        raise
    usage = dict(data.get('usage') or {})
    if not body:
        usage['_skipReason'] = value.get('skipReason') or 'empty_body'
    return body, usage
