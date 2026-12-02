"""公開APIの小さな候補集合。書誌・作品の年代と取得日を分け、本文の創作をしない。"""
import hashlib
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from xml.etree import ElementTree as ET

HANDLES = ('culture_specimens', 'recent_book_margin', 'music_lineage', 'research_window')
ACTOR_IDS = {h: str(uuid.uuid5(uuid.NAMESPACE_URL, 'secondbrain:public-persona:' + h)) for h in HANDLES}
SOURCE_IDS = ('discovery-europeana', 'discovery-ndl', 'discovery-musicbrainz', 'discovery-openalex')
MAX_BYTES = 2_000_000
BOOK_DAYS = 183


def is_actor(actor):
    import open_data
    return actor.get('id') in ACTOR_IDS.values() or open_data.is_actor(actor)


def publication_key(actor, source):
    return actor['id'] + '#' + hashlib.sha256(source['url'].split('#', 1)[0].encode()).hexdigest()


def used(table, actor, source):
    return is_actor(actor) and bool(table.get_item(
        Key={'pk': 'DISCOVERY_USED', 'sk': publication_key(actor, source)}, ConsistentRead=True).get('Item'))


def publication_actions(actor, sources, post_id, created):
    if not is_actor(actor):
        return []
    keys = {publication_key(actor, s) for s in sources if s.get('url')}
    return [{'Put': {'Item': {'pk': 'DISCOVERY_USED', 'sk': key, 'postId': post_id, 'createdAt': created},
                     'ConditionExpression': 'attribute_not_exists(pk)'}} for key in sorted(keys)]


def request_url(source, now):
    day = now.date().isoformat()
    slot = int(now.timestamp()) // 21600
    identity = source['id']
    if identity == SOURCE_IDS[0]:
        # 公式SPARQLはAPIキー不要。毎回1ページのみ、全件収集をしない。
        query = ('PREFIX dc: <http://purl.org/dc/elements/1.1/> '
                 'PREFIX ore: <http://www.openarchives.org/ore/terms/> '
                 'SELECT ?item ?title ?creator WHERE { '
                 '?proxy ore:proxyFor ?item; dc:title ?title; dc:creator ?creator '
                 '} LIMIT 24 OFFSET ' + str((slot % 100) * 24))
        return 'https://api.europeana.eu/sparql/?' + urlencode({'query': query, 'format': 'json'})
    if identity == SOURCE_IDS[1]:
        # 複雑なCQLを避け、公式の小さなRSS書誌取得を1回だけ行う。
        return 'https://ndlsearch.ndl.go.jp/api/opensearch?' + urlencode({
            'mediatype': 'books', 'ndc': str((0, 1, 3, 4, 5, 7, 9)[slot % 7]),
            'from': (now - timedelta(days=BOOK_DAYS)).date().isoformat(), 'until': day, 'cnt': 16})
    if identity == SOURCE_IDS[2]:
        genre = ('jazz', 'classical', 'electronic', 'folk', 'rock', 'ambient')[slot % 6]
        query = 'primarytype:album AND tag:' + genre + ' AND firstreleasedate:[' + (now - timedelta(days=365)).date().isoformat() + ' TO ' + day + ']'
        return 'https://musicbrainz.org/ws/2/release-group/?' + urlencode({'query': query, 'fmt': 'json', 'limit': 24})
    if identity == SOURCE_IDS[3]:
        return 'https://api.openalex.org/works?' + urlencode({
            'filter': 'from_publication_date:' + (now - timedelta(days=90)).date().isoformat() + ',to_publication_date:' + day + ',has_abstract:true,is_retracted:false,type:article',
            'search': ('learning', 'memory', 'music', 'creativity', 'design', 'culture')[slot % 6],
            'sort': 'publication_date:desc', 'per-page': 16})
    raise ValueError('未登録の公開API')


def fetch(source, old):
    import public_feeds as f
    url = request_url(source, datetime.now(timezone.utc))
    # 接続先は上の固定endpointのみ。データ中のURL、リダイレクトは取得しない。
    headers = {'User-Agent': 'SecondBrain-KnowledgeDiscovery/1.0 (personal research; https://musicbrainz.org/)',
               'Accept': ('application/xml' if source['id'] == SOURCE_IDS[1] else
                          'application/sparql-results+json' if source['id'] == SOURCE_IDS[0] else 'application/json'),
               'Accept-Encoding': 'identity'}
    with build_opener(f.NoRedirect()).open(Request(url, headers=headers), timeout=20 if source['id'] == SOURCE_IDS[1] else 12) as response:
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError('公開APIの取得サイズ上限')
        return raw, {}


def text_date(value):
    """月精度は月初。年のみ・未来の月を新刊の確証にしない。"""
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}(?:-\d{2})?', value):
        return None
    try:
        return datetime.fromisoformat(value + ('-01' if len(value) == 7 else '')).replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def book_date(value):
    match = re.fullmatch(r'(\d{4})\.(\d{1,2})(?:\.(\d{1,2}))?', value)
    if not match:
        return value
    return match[1] + '-' + match[2].zfill(2) + ('-' + match[3].zfill(2) if match[3] else '')


def parse(raw, source, now):
    import public_feeds as f
    items = []
    def add(title, url, excerpt, published, label):
        title, excerpt = f.clean(title, 160), f.clean(excerpt, 1000)
        if not title or not f.safe_url(url, source['hosts']):
            return
        if any(i['url'] == url for i in items):
            return
        # hashに確認日時を入れない。既存の公開済みURL重複防止が働く。
        digest = hashlib.sha256((title + '\n' + excerpt).encode()).hexdigest()
        items.append({'id': hashlib.sha256(url.encode()).hexdigest()[:24], 'title': title,
                      'url': url, 'excerpt': excerpt, 'sha256': digest,
                      'publishedAt': published.isoformat(), 'dateLabel': label})
    identity = source['id']
    if identity == SOURCE_IDS[1]:
        if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
            raise ValueError('DTDは受け付けません')
        root = ET.fromstring(raw)
        rss = root.tag.rsplit('}', 1)[-1] == 'rss'
        if not rss and root.tag.rsplit('}', 1)[-1] != 'searchRetrieveResponse':
            raise ValueError('書誌応答ではありません')
        ns = {'rdf': 'http://www.w3.org/1999/02/22-rdf-syntax-ns#',
              'dc': 'http://purl.org/dc/elements/1.1/', 'dct': 'http://purl.org/dc/terms/',
              'dcndl': 'http://ndl.go.jp/dcndl/terms/'}
        if any(n.tag.rsplit('}', 1)[-1] == 'diagnostic' for n in root.iter()):
            raise ValueError('書誌検索エラー')
        for book in (root.findall('./channel/item')[:16] if rss else root.findall('.//dcndl:BibResource', ns)):
            def values(path):
                return [''.join(n.itertext()).strip() for n in book.findall(path, ns)]
            titles = values('dct:title')
            issued = values('dct:date') + values('dct:issued') + values('dc:date')
            issued = [book_date(v) for v in issued]
            if not titles:
                titles = values('dc:title')
            published = next((d for v in issued if (d := text_date(v))), None)
            if not titles or not published or not timedelta(0) <= now - published <= timedelta(days=BOOK_DAYS):
                continue
            url = (book.findtext('link', '') if rss else book.get('{' + ns['rdf'] + '}about', '')).replace('http://', 'https://', 1)
            creators = values('dct:creator') or values('dc:creator') or values('author')
            publishers = values('dct:publisher') or values('dc:publisher')
            subjects = values('dc:subject') + values('dct:subject')
            excerpt = ('出版: ' + ', '.join(issued) + ' / 著者: ' + ', '.join(creators) +
                       ' / 出版社: ' + ', '.join(publishers) + ' / 主題: ' + ', '.join(subjects) +
                       '。書誌情報のみ。本文・目次は未取得。内容や読後感を推測しない。')
            add(titles[0], url, excerpt, published, '出版日（月精度は月初、日不明）')
    else:
        payload = json.loads(raw)
        if identity == SOURCE_IDS[0]:
            for row in payload['results']['bindings']:
                value = lambda key: row.get(key, {}).get('value', '')
                match = re.fullmatch(r'https?://data\.europeana\.eu/item(/[^?#]+)', value('item'))
                if not match:
                    continue
                add(value('title'), 'https://www.europeana.eu/en/item' + match[1],
                    '作者・関係者（原表記、所有者等を含む）: ' + value('creator') + ' / 作品年代: ' + value('year') +
                    ' / 解説: ' + value('description') + '。所蔵資料の書誌。新作・現在展示中を意味しない。図版未取得。',
                    now, '資料確認日（制作日・公開日ではない）')
        elif identity == SOURCE_IDS[2]:
            for row in payload['release-groups']:
                try:
                    key = str(uuid.UUID(row['id']))
                except (ValueError, KeyError):
                    continue
                issued = row.get('first-release-date', '')
                published = text_date(issued)
                if not published or not timedelta(0) <= now - published <= timedelta(days=365):
                    continue
                artists = ', '.join(x.get('name', '') for x in row.get('artist-credit', []) if isinstance(x, dict))
                if not artists.strip():
                    continue
                add(row.get('title', ''), 'https://musicbrainz.org/release-group/' + key,
                    'アーティスト: ' + artists + ' / 初出日: ' + issued + ' / 種類: ' + row.get('primary-type', '') +
                    '。コミュニティ編集の作品情報。音源・歌詞は未取得。未試聴の感想や影響関係を作らない。',
                    published, 'MusicBrainz初出日（月精度は月初）')
        elif identity == SOURCE_IDS[3]:
            for row in payload['results']:
                published = text_date(row.get('publication_date'))
                if row.get('is_retracted') or not published or not timedelta(0) <= now - published <= timedelta(days=90):
                    continue
                index = row.get('abstract_inverted_index') or {}
                words = {}
                for word, positions in index.items():
                    for pos in positions[:1000]:
                        if isinstance(pos, int) and 0 <= pos < 100:
                            words[pos] = word
                if not words:
                    continue
                abstract = ' '.join(words[p] for p in sorted(words))[:650]
                authors = ', '.join(a.get('author', {}).get('display_name', '') for a in row.get('authorships', [])[:3])
                add(row.get('title', ''), row.get('id', ''),
                    '著者: ' + authors + ' / DOI: ' + str(row.get('doi') or '未収録') +
                    ' / 研究要旨（冒頭のみ）: ' + abstract +
                    '。本文未取得・査読状態未確認。要旨で確認できない結果・数値・因果を補わない。',
                    published, 'OpenAlex収録の出版日')
        else:
            raise ValueError('未登録の公開API')
    return sorted(items, key=lambda i: i['publishedAt'], reverse=True)[:8]
