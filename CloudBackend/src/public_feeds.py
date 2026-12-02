"""公開RSS/Atomを共有取得する。LLM・記事本文取得・任意URLへのアクセスは行わない。"""
import gzip
import io
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, Future
from threading import Lock
from datetime import datetime, timezone
import knowledge_apis
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urljoin
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree as ET

SOURCES = json.loads(Path(__file__).with_name('public_feed_sources.json').read_text())
PARTITION = 'PUBLIC_FEEDS'
MAX_BYTES = 5_000_000
MAX_ITEMS = 8
MAX_REFERENCES = 2
MONITORED_SOURCE_IDS = {'jma-alert', 'jma-earthquake', 'shinagawa-alert', 'shinagawa-ward',
                        'kagoshima-alert', 'kagoshima-volcano', 'kagoshima-disaster',
                        'kagoshima-pref', 'kagoshima-city', 'pigeon', 'mhlw',
                        'mingeikan-emergency', 'tobikan-emergency', 'mot-emergency', 'caa-recall-emergency'}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('転送先は自動取得しません')


def failure_code(exc):
    if isinstance(exc, HTTPError):
        return 'http_' + str(exc.code) if isinstance(exc.code, int) and 100 <= exc.code <= 599 else 'http_error'
    if isinstance(exc, TimeoutError) or isinstance(exc, URLError) and isinstance(exc.reason, TimeoutError):
        return 'timeout'
    if isinstance(exc, (ValueError, ET.ParseError)):
        return 'invalid_response'
    return 'request_failed'


def fetch(source, old):
    if source.get('format') == 'openData':
        from open_data import source_key
        source_key(source)
    if source.get('format') == 'knowledgeAPI':
        import knowledge_discovery
        return knowledge_discovery.fetch(source, old)
    headers = {'User-Agent': 'SecondBrain-PersonalFeeds/1.0', 'Accept-Encoding': 'identity'}
    for field, header in [('etag', 'If-None-Match'), ('lastModified', 'If-Modified-Since')]:
        if old.get(field):
            headers[header] = old[field]
    try:
        with build_opener(NoRedirect()).open(Request(source['url'], headers=headers), timeout=15 if source.get('format') == 'openData' else 4) as response:
            data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError('取得サイズ上限')
            # identity指定でもgzipを返す公式配信に対応。展開後も同じ上限。
            if data.startswith(b'\x1f\x8b'):
                with gzip.GzipFile(fileobj=io.BytesIO(data)) as compressed:
                    data = compressed.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    raise ValueError('展開サイズ上限')
            return data, {k: response.headers[v][:500] for k, v in [('etag', 'ETag'), ('lastModified', 'Last-Modified')] if response.headers.get(v)}
    except HTTPError as exc:
        if exc.code == 304:
            return None, {}
        raise


def clean(value, limit):
    return re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]*>', ' ', value or ''))).strip()[:limit]


def date(value):
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        try:
            result = parsedate_to_datetime(value)
        except (ValueError, TypeError):
            return None
    return result.astimezone(timezone.utc) if result.tzinfo else None


def safe_url(value, hosts):
    try:
        p = urlsplit(value)
        return (len(value) <= 1000 and p.scheme == 'https' and not p.username and not p.password
                and p.port in (None, 443) and p.hostname in hosts)
    except ValueError:
        return False


def parse(data, source, now):
    if source.get('format') == 'openData':
        import open_data
        return open_data.parse(data, source, now)
    if source.get('format') == 'knowledgeAPI':
        import knowledge_discovery
        return knowledge_discovery.parse(data, source, now)
    if source.get('format') in knowledge_apis.FORMATS:
        return knowledge_apis.parse(data, source, now)
    if source.get('format') in ('museumHtml', 'recallHtml'):
        import official_watch
        return official_watch.parse(data, source, now)
    if source.get('format') in ('pokemon', 'pigeon'):
        payload = json.loads(data)
        root = ET.Element('rss')
        pokemon = source['format'] == 'pokemon'
        for item in payload['results' if pokemon else 'items'][:2000]:
            if not pokemon and item.get('category') != '商品・サービス':
                continue
            node = ET.SubElement(root, 'item')
            values = {'title': item.get('title', ''),
                      'link': urljoin(source['url'], item.get('full_uniq' if pokemon else 'permalink', '')),
                      'description': item.get('txt_1' if pokemon else 'summary', ''),
                      'pubDate': item.get('start_date' if pokemon else 'date', '').replace('.', '-') + 'T00:00:00+09:00'}
            for key, value in values.items():
                ET.SubElement(node, key).text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', value)
        data = ET.tostring(root)
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        raise ValueError('DTDは受け付けません')
    root = ET.fromstring(data)
    if root.tag.rsplit('}', 1)[-1] not in ('rss', 'RDF', 'feed'):
        raise ValueError('RSS/Atomではありません')
    items, seen = [], set()
    for entry in root.iter():
        if entry.tag.rsplit('}', 1)[-1] not in ('item', 'entry'):
            continue
        fields = {node.tag.rsplit('}', 1)[-1]: node for node in entry}
        def value(*names):
            for name in names:
                node = fields.get(name)
                if node is not None:
                    return ''.join(node.itertext()).strip()
            return ''
        link = value('link')
        if link.startswith('http://'):
            link = 'https://' + link[7:]
        for node in entry:
            if node.tag.rsplit('}', 1)[-1] == 'link' and node.get('rel', 'alternate') == 'alternate':
                link = node.get('href') or link
                break
        title = clean(value('title'), 160)
        published = next((parsed for name in ('published', 'pubDate', 'date', 'updated') for node in entry
                          if node.tag.rsplit('}', 1)[-1] == name
                          for parsed in [date(''.join(node.itertext()).strip())] if parsed), None)
        # 発表日時が不明・未来・保存期間外の情報を最新情報として使わない。
        if not title or not safe_url(link, source['hosts']) or not published:
            continue
        age = (now - published).total_seconds()
        if age < -300 or age > source['maxAgeSeconds']:
            continue
        description = value('description', 'summary', 'content')
        region_text = title + ' ' + description + ' ' + value('author')
        if source.get('regionTerms') and not any(t in region_text for t in source['regionTerms']):
            continue
        if source.get('titleTerms') and not any(t in title for t in source['titleTerms']):
            continue
        summary = clean(description, 320)
        from news_images import feed_image
        image = feed_image(entry, link)
        identity = hashlib.sha256(link.encode()).hexdigest()[:24]
        digest = hashlib.sha256((title + '\n' + summary + '\n' + published.isoformat()).encode()).hexdigest()
        if identity in seen:
            continue
        seen.add(identity)
        items.append({'id': identity, 'title': title, 'url': link, 'publishedAt': published.isoformat(),
                      'excerpt': summary, 'sha256': digest, **({'imageURL': image} if image else {})})
    return sorted(items, key=lambda i: i['publishedAt'], reverse=True)[:MAX_ITEMS]


def settings(table):
    return table.get_item(Key={'pk': 'SYSTEM', 'sk': 'PUBLIC_FEED_SETTINGS'}, ConsistentRead=True).get('Item', {'enabled': True, 'revision': 0})


def records(table):
    result, cursor = {}, None
    while True:
        args = dict(KeyConditionExpression='pk = :pk', ExpressionAttributeValues={':pk': PARTITION}, ConsistentRead=True, Limit=50)
        if cursor: args['ExclusiveStartKey'] = cursor
        page = table.query(**args)
        result.update({i['sk']: i for i in page.get('Items', [])})
        cursor = page.get('LastEvaluatedKey')
        if not cursor: return result


def refresh(table, now, reader=None, source_ids=None, interval_seconds=None):
    # 同一URL・同一validatorの全国/地域別配信を1回のHTTPに共有。
    if reader is None:
        pending, lock = {}, Lock()
        def reader(source, old):
            key = (source['url'], old.get('etag'), old.get('lastModified'))
            with lock:
                owner = key not in pending
                future = pending.setdefault(key, Future())
            if owner:
                try:
                    future.set_result(fetch(knowledge_apis.request_source(source, now),
                        {} if source.get('format') == 'openLibrary' else old))
                except Exception as exc:
                    future.set_exception(exc)
            return future.result()
    if not settings(table)['enabled']:
        return {'state': 'disabled'}
    epoch = int(now.timestamp())
    def one(source):
        key = {'pk': PARTITION, 'sk': source['id']}
        interval = min(source['intervalSeconds'], interval_seconds or
                       (600 if source['id'] in MONITORED_SOURCE_IDS else source['intervalSeconds']))
        try:
            claimed = table.update_item(Key=key, UpdateExpression='SET nextAttempt = :next, lastAttemptAt = :at',
                ConditionExpression='attribute_not_exists(nextAttempt) OR nextAttempt <= :now',
                ExpressionAttributeValues={':next': epoch + interval, ':now': epoch, ':at': now.isoformat()},
                ReturnValues='ALL_OLD').get('Attributes', {})
        except Exception as exc:
            if getattr(exc, 'response', {}).get('Error', {}).get('Code') == 'ConditionalCheckFailedException':
                return 'not_due'
            raise
        try:
            raw, validators = reader(source, claimed)
            items = parse(raw, source, now) if raw is not None else claimed.get('items', [])
            if raw is not None:
                import official_watch
                items = official_watch.observations(items, claimed, now)
            if raw is None and 'checkedEpoch' not in claimed:
                raise ValueError('初回304')
            # 停止中に取得が完了した場合も、新しい情報として公開しない。
            if not settings(table)['enabled']:
                return 'disabled'
            table.update_item(Key=key,
                UpdateExpression='SET #items = :items, checkedAt = :at, checkedEpoch = :epoch, #s = :s, etag = :etag, lastModified = :modified REMOVE errorCode, lastErrorAt',
                ConditionExpression='lastAttemptAt = :at', ExpressionAttributeNames={'#s': 'state', '#items': 'items'},
                ExpressionAttributeValues={':items': items, ':at': now.isoformat(), ':epoch': epoch, ':s': 'ok',
                    ':etag': validators.get('etag', claimed.get('etag', '') if raw is None else ''),
                    ':modified': validators.get('lastModified', claimed.get('lastModified', '') if raw is None else '')})
            return 'ok'
        except Exception as exc:
            table.update_item(Key=key, UpdateExpression='SET #s = :s, errorCode = :code, lastErrorAt = :at', ConditionExpression='lastAttemptAt = :at',
                ExpressionAttributeNames={'#s': 'state'}, ExpressionAttributeValues={':s': 'failed', ':at': now.isoformat(), ':code': failure_code(exc)})
            return 'failed'
    with ThreadPoolExecutor(max_workers=4) as pool:
        states = list(pool.map(one, [s for s in SOURCES if not s.get('disabled') and (source_ids is None or s['id'] in source_ids)]))
    return {'state': 'checked', 'checked': states.count('ok'), 'failed': states.count('failed'), 'notDue': states.count('not_due')}


def snapshot(table, now):
    config, cached = settings(table), records(table)
    result = []
    for source in SOURCES:
        old = cached.get(source['id'], {})
        if source.get('disabled'):
            result.append({**source, 'state': 'waitingKey', 'stale': True, 'items': [], 'checkedAt': None, 'lastAttemptAt': None})
            continue
        stale = int(now.timestamp()) - int(old.get('checkedEpoch', 0)) > source['freshSeconds']
        items = [i for i in old.get('items', []) if date(i['publishedAt']) and
                 -300 <= (now - date(i['publishedAt'])).total_seconds() <= source['maxAgeSeconds']]
        state = old.get('state', 'notChecked')
        # 一時的な制限・通信障害だけなら、通常資料は鮮度内の検証済みcacheを継続する。
        # 緊急候補はstate=okだけを使うため、この状態では緊急判定へ進まない。
        if (state == 'failed' and not stale and items and old.get('errorCode') in
                {'http_429', 'http_500', 'http_502', 'http_503', 'http_504', 'timeout', 'request_failed'}):
            state = 'cached'
        result.append({**source, 'state': state, 'lastFetchState': old.get('state', 'notChecked'), 'stale': stale,
                       'checkedAt': old.get('checkedAt'), 'lastAttemptAt': old.get('lastAttemptAt'),
                       'errorCode': old.get('errorCode'), 'lastErrorAt': old.get('lastErrorAt'), 'items': items})
    return {'enabled': config['enabled'], 'revision': config.get('revision', 0), 'sources': result,
            'maxReferences': MAX_REFERENCES, 'maxExcerptCharacters': 1900,
            'notice': '地震・気象情報は定期確認です。緊急地震速報や即時通知・避難判断の代替にはなりません。天気は全国の概況で、現在地の予報ではありません。'}


def terms(text):
    text = re.sub(r'\s+', '', text.lower())
    return set(re.findall(r'[a-z0-9]{2,}', text)) | {text[i:i+2] for i in range(len(text)-1) if re.fullmatch(r'[ぁ-んァ-ヶ一-龠]{2}', text[i:i+2])}


def references(table, actor, now, *, available=None):
    topics = actor.get('topics', [])
    theme = ' '.join(topics) if isinstance(topics, list) else str(topics)
    wanted = terms(theme + ' ' + actor.get('externalSearchTopics', ''))
    if not wanted:
        return []
    view = snapshot(table, now)
    if not view['enabled']:
        return []
    candidates = []
    for source in view['sources']:
        if source.get('monitorOnly'):
            continue
        if source.get('personaIds') and actor.get('id') not in source['personaIds']:
            continue
        allowed_sources = actor.get('publicFeedSourceIds')
        if allowed_sources is not None and source['id'] not in allowed_sources:
            continue
        if source.get('disabled') or source['stale'] or source['state'] not in ('ok', 'cached'):
            continue
        category_score = len(wanted & terms(' '.join(source['topics'])))
        for item in source['items']:
            if source.get('format') in ('knowledgeAPI', 'openData'):
                import knowledge_discovery
                if knowledge_discovery.used(table, actor, item):
                    continue
            score = len(wanted & terms(item['title'] + ' ' + item['excerpt'])) + category_score
            if score:
                candidates.append((score, item['publishedAt'], source, item))
    result, seen = [], set()
    ranked = sorted(candidates, key=lambda x: (x[0], x[1]), reverse=True)
    if available is not None:
        ranked = ranked[:32]  # 通常枠での紹介済み照合も小さな候補集合に限定する。
    for _, _, source, item in ranked:
        # 同じ記事や同一見出しを媒体間でも重複させない。
        identity = re.sub(r'\W+', '', item['title']).lower()
        if item['url'] in seen or identity in seen:
            continue
        reference = {'id': 'feed-' + source['id'] + '-' + item['id'], 'sha256': item['sha256'],
            'title': (source['name'] + ': ' + item['title'])[:200], 'url': item['url'],
            'publishedAt': item['publishedAt'], 'checkedAt': source['checkedAt'], 'kind': 'publicFeed',
            **{k: item[k] for k in ('imageURL', 'imageSourceURL', 'imageLicense', 'imageCredit') if item.get(k)},
            'excerpt': (('初刊年（登録情報）: ' + item['publishedAt'][:4] if item.get('publicationPrecision') == 'year' else item.get('dateLabel', '掲載・発表日') + ': ' + item['publishedAt']) + ' / 確認: ' + source['checkedAt'] + '\n' + item['title'] + '\n' + item['url'] + '\n' + item['excerpt'])[:1900 if source.get('format') == 'openData' else 500]}
        # 上位2件を切り出す前に紹介済み等を除き、次の候補まで進む。
        if available is not None and not available(reference):
            continue
        seen.update((item['url'], identity))
        result.append(reference)
        if len(result) == MAX_REFERENCES:
            break
    return result
