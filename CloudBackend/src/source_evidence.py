"""見出しだけの共有資料を、許可済みWeb検索1回で補う。結果は6時間共有する。"""
import hashlib
import json
import knowledge_discovery
import monthly_budget
from domain import source_settings

PARTITION = 'SOURCE_EVIDENCE'
POLICY = 'thin-feed-evidence-v1'


def needs_research(actor, sources):
    if (not sources or not actor.get('externalSearchEnabled') or actor.get('externalSearchMode') == 'youtube'
            or knowledge_discovery.is_actor(actor)):
        return False
    def content_length(source):
        parts = source.get('excerpt', '').split('\n', 3)
        return len(parts[3].strip()) if len(parts) == 4 else 0
    return all(source.get('kind') == 'publicFeed' and content_length(source) < 180 for source in sources)


def supplement(service, actor, model, now, sources):
    settings = source_settings({}, actor)
    # 外部へ送るのは許可済みの公開テーマと公開見出しだけ。人物指示・履歴は渡さない。
    theme = (settings['externalSearchTopics'][:250] + '\n対象の公開見出し: ' + sources[0]['title'][:200])[:500]
    identity = hashlib.sha256(json.dumps({'model': model, 'theme': theme,
        'domains': settings['externalSearchDomains'], 'policy': POLICY}, sort_keys=True).encode()).hexdigest()
    epoch = int(now.timestamp())
    old = service.get(PARTITION, identity) or {}
    if int(old.get('retryAfter', 0)) > epoch:
        return old.get('sources', []), {}
    table = service.services()[0]
    try:
        table.update_item(Key={'pk': PARTITION, 'sk': identity},
            UpdateExpression='SET retryAfter = :until, #state = :state, expiresAt = :expiry, sources = :empty',
            ConditionExpression='attribute_not_exists(retryAfter) OR retryAfter <= :now',
            ExpressionAttributeNames={'#state': 'state'},
            ExpressionAttributeValues={':until': epoch + 120, ':now': epoch, ':state': 'running', ':expiry': epoch + 7 * 86400, ':empty': []})
    except Exception:
        return [], {}
    try:
        found, usage = service.search_specialty({**actor, 'externalSearchTopics': theme}, model, now)
        value, delay = {'state': 'ready', 'sources': found[:2]}, 21600
    except monthly_budget.BudgetStopped:
        raise
    except Exception:
        found, usage = [], {}
        value, delay = {'state': 'unavailable', 'sources': []}, 900
    try:
        table.put_item(Item={'pk': PARTITION, 'sk': identity, **value, 'checkedAt': now.isoformat(),
            'retryAfter': epoch + delay, 'expiresAt': epoch + 7 * 86400})
    except Exception:
        # 補足資料と取得済みusageは保持し、cache保存失敗で検索を再実行しない。
        pass
    return found[:2], usage
