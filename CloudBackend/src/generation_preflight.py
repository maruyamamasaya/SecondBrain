"""自動投稿の変更検知。本文や秘密値を保存せず、有料APIより前に判定する。"""
import hashlib
import json


def fingerprint(actor, config, documents, cached_sources, selected_news, *, source_policy=None):
    # 確認日時・取得順・URL画像の変化では再生成しない。本文のhashを正本にする。
    sources = list(cached_sources) + ([selected_news] if selected_news else [])
    payload = {
        'actor': {k: actor.get(k) for k in ('id', 'revision', 'topics', 'instructions', 'documentIds',
                  'externalSearchEnabled', 'externalSearchTopics', 'externalSearchDomains', 'publicFeedSourceIds',
                  'externalSearchMode', 'youtubeSettings', 'imageSelectionPolicy', 'imageSelectionInstructions')},
        'model': config['model'], 'settingsRevision': config.get('revision'),
        'documents': sorted((d['id'], d.get('sha256'), d.get('revision')) for d in documents),
        'sources': sorted((s['id'], s.get('sha256')) for s in sources),
    }
    if source_policy:
        payload['sourcePolicy'] = source_policy
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def reason(previous, digest, epoch):
    if (previous.get('fingerprint') == digest
            and int(previous.get('checkedEpoch', 0)) <= epoch < int(previous.get('retryAfter', 0))):
        return 'preflight_unchanged_sources'
    return None


def checkpoint(actor_id, digest, epoch, state, news, has_sources):
    # 失敗は30分、話題不足は6時間。成功した創作は止めず、ニュースは更新待ち。
    delay = (24 if has_sources else 6) * 3600 if news and state == 'posted' else (
        6 * 3600 if state in ('skipped', 'repeated') else 1800 if state == 'running' else 0)
    return {'pk': 'GENERATION_PREFLIGHT', 'sk': actor_id, 'fingerprint': digest,
            'checkedEpoch': epoch, 'retryAfter': epoch + delay, 'state': state,
            'expiresAt': epoch + 90 * 86400}
