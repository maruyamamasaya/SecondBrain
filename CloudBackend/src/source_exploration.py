"""公開テーマから資料を探す。ニュース配信とは分離し、本文取得・任意URL取得をしない。"""
import hashlib
import json
import re
from urllib.parse import urlencode, quote
from urllib.request import Request, build_opener
from xml.etree import ElementTree as ET

from domain import Invalid
import public_feeds as feeds

PROVIDERS = {
    'ndl': '国立国会図書館：文化・工芸・アニメ等の書誌。本文未取得。',
    'crossref': 'Crossref：テーマに関連する論文の書誌。本文未取得。',
    'wikipedia': '日本語Wikipedia：背景・用語の探索。一次資料ではない。',
}
PARTITION = 'SOURCE_EXPLORATION'
MAX_BYTES = 1_000_000
CACHE_SECONDS = 21600


def validate(provider, query):
    if not isinstance(provider, str) or provider not in PROVIDERS:
        raise Invalid('探索先を指定してください')
    if not isinstance(query, str) or not query.strip() or len(query) > 100 or any(ord(c) < 32 for c in query):
        raise Invalid('公開検索語は1〜100文字で指定してください')
    return query.strip()


def endpoint(provider, query):
    query = validate(provider, query)
    if provider == 'ndl':
        # CQLの構文を検索語から注入させない。
        literal = query.replace('\\', '\\\\').replace('"', '\\"')
        return 'https://ndlsearch.ndl.go.jp/api/sru?' + urlencode({
            'operation': 'searchRetrieve', 'version': '1.2', 'recordSchema': 'dcndl',
            'recordPacking': 'xml', 'maximumRecords': 5, 'query': 'anywhere="' + literal + '"'})
    if provider == 'crossref':
        return 'https://api.crossref.org/works?' + urlencode({'query.bibliographic': query, 'rows': 5})
    return 'https://ja.wikipedia.org/w/api.php?' + urlencode({
        'action': 'query', 'list': 'search', 'srsearch': query, 'srnamespace': 0,
        'srlimit': 5, 'srprop': 'snippet', 'format': 'json'})


def fetch(provider, query):
    request = Request(endpoint(provider, query), headers={
        'User-Agent': 'SecondBrain-SourceExploration/1.0 (personal research)',
        'Accept-Encoding': 'identity'})
    with build_opener(feeds.NoRedirect()).open(request, timeout=6) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('探索応答のサイズ上限')
    return raw


def parse(provider, raw):
    result = []
    def add(title, url, excerpt, hosts):
        title = feeds.clean(title, 160)
        if not title or not isinstance(url, str) or not feeds.safe_url(url, hosts):
            return
        if any(s['url'] == url for s in result):
            return
        excerpt = feeds.clean(excerpt, 850)
        result.append({'id': 'explore-' + hashlib.sha256(url.encode()).hexdigest()[:24],
            'url': url, 'title': title, 'excerpt': excerpt, 'kind': 'exploration', 'provider': provider,
            'sha256': hashlib.sha256((title + '\n' + excerpt).encode()).hexdigest()})
    if provider == 'ndl':
        if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
            raise ValueError('DTDは受け付けません')
        root = ET.fromstring(raw)
        if root.tag.rsplit('}', 1)[-1] != 'searchRetrieveResponse' or any(n.tag.rsplit('}', 1)[-1] == 'diagnostic' for n in root.iter()):
            raise ValueError('書誌検索の応答が不正です')
        for node in root.iter('{http://ndl.go.jp/dcndl/terms/}BibResource'):
            def values(name):
                return [feeds.clean(''.join(n.itertext()), 180) for n in node if n.tag.rsplit('}', 1)[-1] == name]
            title = values('title')
            url = node.get('{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about', '').replace('http://', 'https://', 1)
            add(title[0] if title else '', url,
                '書誌のみ。本文・目次は未取得。出版表記: ' + ', '.join(values('date') + values('issued')) +
                ' / 著者: ' + ', '.join(values('creator')) + ' / 出版社: ' + ', '.join(values('publisher')) +
                '。取得日は出版日ではなく、新刊とは限らない。', {'ndlsearch.ndl.go.jp'})
    elif provider == 'crossref':
        data = json.loads(raw)
        if data.get('status') != 'ok' or not isinstance(data.get('message', {}).get('items'), list):
            raise ValueError('論文検索の応答が不正です')
        for row in data['message']['items'][:5]:
            doi = row.get('DOI', '')
            titles = row.get('title') or []
            if not isinstance(doi, str) or not re.fullmatch(r'10\.\d{4,9}/[^\s]+', doi) or not isinstance(titles, list):
                continue
            dates = (row.get('published') or {}).get('date-parts') or []
            add(titles[0] if titles else '', 'https://doi.org/' + quote(doi, safe='/'),
                '論文の書誌のみ。本文・要旨・研究結果は未取得。出版日原データ: ' + json.dumps(dates)[:100] +
                ' / 出版者: ' + str(row.get('publisher', ''))[:150] +
                '。査読・撤回状態は未確認。新しい研究成果とは限らない。', {'doi.org'})
    else:
        data = json.loads(raw)
        if not isinstance(data.get('query', {}).get('search'), list):
            raise ValueError('背景検索の応答が不正です')
        for row in data['query']['search'][:5]:
            title = row.get('title', '')
            if not isinstance(title, str):
                continue
            add(title, 'https://ja.wikipedia.org/wiki/' + quote(title, safe=''),
                '二次資料の検索抜粋（本文・一次資料は未取得）: ' + str(row.get('snippet', ''))[:600] +
                '。新着情報の根拠にはしない。', {'ja.wikipedia.org'})
    return result[:5]


def search(s, provider, query):
    query = validate(provider, query)
    epoch = int(s.datetime.now(s.timezone.utc).timestamp())
    identity = hashlib.sha256((provider + '\n' + query).encode()).hexdigest()
    old = s.get(PARTITION, identity) or {}
    if int(old.get('retryAfter', 0)) > epoch:
        return {**old['result'], 'cached': True}
    table = s.services()[0]
    # 同時呼出しと失敗連打を抑制。検索語・取得先だけを共有し、人物情報は外部へ送らない。
    try:
        table.update_item(Key={'pk': PARTITION, 'sk': identity},
            UpdateExpression='SET retryAfter = :until, #result = :pending, expiresAt = :expiry',
            ConditionExpression='attribute_not_exists(retryAfter) OR retryAfter <= :now',
            ExpressionAttributeNames={'#result': 'result'},
            ExpressionAttributeValues={':until': epoch + 120, ':now': epoch, ':expiry': epoch + 7 * 86400,
                ':pending': {'provider': provider, 'query': query, 'state': 'running', 'sources': []}})
    except Exception as exc:
        if getattr(exc, 'response', {}).get('Error', {}).get('Code') == 'ConditionalCheckFailedException':
            return {'provider': provider, 'query': query, 'state': 'running', 'sources': [], 'cached': True}
        raise
    try:
        sources = parse(provider, fetch(provider, query))
        value = {'provider': provider, 'query': query, 'state': 'completed', 'sources': sources,
                 'checkedAt': s.stamp(), 'notice': PROVIDERS[provider] + ' 検索完了は投稿完了ではない。'}
        delay = CACHE_SECONDS
    except (ValueError, TypeError, KeyError, AttributeError, OSError, ET.ParseError):
        value = {'provider': provider, 'query': query, 'state': 'unavailable', 'sources': [],
                 'checkedAt': s.stamp(), 'notice': '探索先を取得できません。新着なしとは判断しません。'}
        delay = 900
    table.put_item(Item={'pk': PARTITION, 'sk': identity, 'retryAfter': epoch + delay,
                        'expiresAt': epoch + 7 * 86400, 'result': value})
    return {**value, 'cached': False}


def tools():
    return [{'type': 'function', 'name': 'explore_public_sources', 'strict': True,
        'description': 'ニュース配信以外の資料を公開テーマから探索する。ndlは文化・工芸・アニメ等の書誌、crossrefは研究、wikipediaは背景用語。一次情報・新着の確認と投稿判断は担当へ依頼する。非公開情報を検索語へ含めない。',
        'parameters': {'type': 'object', 'properties': {
            'provider': {'type': 'string', 'enum': list(PROVIDERS)},
            'query': {'type': 'string', 'minLength': 1, 'maxLength': 100}},
            'required': ['provider', 'query'], 'additionalProperties': False}}]
