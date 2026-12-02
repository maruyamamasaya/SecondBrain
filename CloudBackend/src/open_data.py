"""無料公開資料の固定API境界。画像URLと出典ページを分け、取得日を制作日へ転用しない。"""
import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from urllib.parse import urlencode, quote
from xml.etree import ElementTree as ET

DEFINITIONS = [
    ('chicago', 'art_chicago', '絵画の読解室', '作品解説を読む', '美術 絵画 技法 構図 シカゴ', ['www.artic.edu', 'artic.edu'], 'art'),
    ('cleveland', 'art_cleveland', '工芸と美の来歴', '工芸と美術の背景', '美術 工芸 日本美術 文化 技法 クリーブランド', ['www.clevelandart.org', 'clevelandart.org'], 'art'),
    ('arxiv', 'arxiv_frontier', '数理とAIの前線', '数理とAIの研究', 'AI 数学 物理 研究 論文 arXiv', ['arxiv.org'], 'research'),
    ('europepmc', 'life_research', '生命研究の手帖', '生命科学の研究', '生命 科学 研究 記憶 生物 医学', ['europepmc.org'], 'research'),
    ('nasa', 'nasa_archive', '宇宙探査の記録室', '宇宙探査と観測', '宇宙 天文 探査 NASA 星', ['images.nasa.gov'], 'space'),
    ('loc', 'history_archive', '地図と記憶の書庫', '地図と歴史資料', '歴史 地図 写真 都市 文化 資料', ['www.loc.gov', 'loc.gov'], 'history'),
    ('worldbank', 'world_indicators', '世界を読む統計室', '世界の比較統計', '統計 世界 人口 社会 経済 教育', ['data.worldbank.org'], 'stats'),
    ('estat', 'japan_statistics', '日本の暮らし統計', '日本の政府統計', '日本 統計 人口 家計 労働 暮らし', ['www.e-stat.go.jp'], 'stats'),
    ('gbif', 'nature_records', '生きものの記録帖', '生物と分布の記録', '自然 生物 分布 観察 標本 日本', ['www.gbif.org'], 'nature'),
    ('nobel', 'discovery_lineage', '発見の系譜', '受賞理由と発見史', '科学 発見 歴史 ノーベル 文学 経済', ['www.nobelprize.org'], 'history'),
]
ACTOR_IDS = {key: str(uuid.uuid5(uuid.NAMESPACE_URL, 'secondbrain:public-persona:' + handle)) for key, handle, *_ in DEFINITIONS}
SOURCE_IDS = {'open-data-' + key for key in ACTOR_IDS}
IMAGE_HOSTS = {'chicago': {'www.artic.edu'}, 'cleveland': {'openaccess-cdn.clevelandart.org'},
               'nasa': {'images-assets.nasa.gov'}}


def is_actor(actor):
    return actor.get('id') in ACTOR_IDS.values()


def source_key(source):
    key = source['id'].removeprefix('open-data-')
    if key not in ACTOR_IDS:
        raise ValueError('未登録の公開API')
    return key


def request_source(source, now):
    key = source_key(source)
    slot = int(now.timestamp()) // 21600
    urls = {
        'chicago': 'https://api.artic.edu/api/v1/artworks/search?' + urlencode({'query[term][is_public_domain]': 'true', 'limit': 16, 'page': 1 + slot % 20, 'fields': 'id,title,description,short_description,image_id,is_public_domain,date_display,artist_display,medium_display'}),
        'cleveland': 'https://openaccess-api.clevelandart.org/api/artworks/?' + urlencode({'limit': 12, 'skip': (slot % 40) * 12, 'cc0': 1, 'has_image': 1, 'has_description': 1}),
        'arxiv': 'https://export.arxiv.org/api/query?' + urlencode({'search_query': ('cat:cs.AI', 'cat:cs.LG', 'cat:quant-ph', 'cat:math.PR')[slot % 4], 'max_results': 12, 'sortBy': 'submittedDate', 'sortOrder': 'descending'}),
        'europepmc': 'https://www.ebi.ac.uk/europepmc/webservices/rest/search?' + urlencode({'query': ('memory', 'neuroscience', 'ecology', 'development')[slot % 4] + ' AND HAS_ABSTRACT:Y AND FIRST_PDATE:[' + str(now.year - 1) + '-01-01 TO ' + now.date().isoformat() + ']', 'format': 'json', 'resultType': 'core', 'pageSize': 12, 'sort_date': 'y'}),
        'nasa': 'https://images-api.nasa.gov/search?' + urlencode({'q': ('nebula', 'moon exploration', 'Mars geology', 'space telescope')[slot % 4], 'media_type': 'image', 'page_size': 12, 'page': 1 + (slot // 4) % 5}),
        # LoCが公式配布する約168KB・100件の地図標本。検索APIの403時にも同館の一次資料を使う。
        'loc': 'https://loc-sanborn-maps.s3.amazonaws.com/sample-data/metadata.json',
        'worldbank': 'https://api.worldbank.org/v2/country/JP;US;DE;KR/indicator/' + ('SP.POP.TOTL', 'SP.DYN.LE00.IN', 'EG.ELC.RNEW.ZS', 'SE.TER.ENRR')[slot % 4] + '?format=json&mrnev=3&per_page=20',
        'gbif': 'https://api.gbif.org/v1/occurrence/search?' + urlencode({'country': 'JP', 'hasCoordinate': 'true', 'mediaType': 'StillImage', 'limit': 12, 'offset': (slot % 40) * 12}),
        'nobel': 'https://api.nobelprize.org/2.1/nobelPrizes?' + urlencode({'nobelPrizeYear': now.year - 1 - slot % 30, 'limit': 6}),
    }
    if key == 'estat':
        raise ValueError('e-Stat appID待ち・取得休止')
    return {**source, 'url': urls[key]}


def parse(raw, source, now):
    from public_feeds import clean, safe_url
    key = source_key(source)
    items, seen = [], set()

    def add(title, url, text, *, date_label='資料確認日（制作・発表日ではない）', image=None, license='', credit=''):
        title, text = clean(str(title or ''), 180), clean(str(text or ''), 1800)
        if not title or not text or not isinstance(url, str) or not safe_url(url, source['hosts']) or url in seen:
            return
        seen.add(url)
        value = {'id': hashlib.sha256(url.encode()).hexdigest()[:24], 'title': title, 'url': url,
                 'publishedAt': now.isoformat(), 'dateLabel': date_label, 'excerpt': text,
                 'sha256': hashlib.sha256((title + '\n' + text).encode()).hexdigest()}
        if image and safe_url(image, IMAGE_HOSTS.get(key, set())):
            value.update(imageURL=image, imageSourceURL=url, imageLicense=license, imageCredit=clean(credit, 300))
        items.append(value)

    if key == 'arxiv':
        if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
            raise ValueError('DTDは受け付けません')
        root = ET.fromstring(raw)
        ns = {'a': 'http://www.w3.org/2005/Atom'}
        for row in root.findall('a:entry', ns)[:24]:
            url = row.findtext('a:id', '', ns).replace('http://', 'https://', 1)
            authors = ', '.join(x.findtext('a:name', '', ns) for x in row.findall('a:author', ns)[:3])
            add(row.findtext('a:title', '', ns), url, '著者: ' + authors + ' / 登録日: ' + row.findtext('a:published', '', ns) + ' / 要旨: ' + row.findtext('a:summary', '', ns) + '。プレプリント。査読済み・確立した定説とは扱わない。')
        return items[:8]
    data = json.loads(raw)
    if key in ('chicago', 'cleveland'):
        for row in data.get('data', [])[:40]:
            description = row.get('description') or row.get('short_description')
            if not description:
                continue
            if key == 'chicago':
                identity = str(row.get('id', ''))
                if not identity.isdigit():continue
                url = 'https://www.artic.edu/artworks/' + identity
                image_id = row.get('image_id') or ''
                image = 'https://www.artic.edu/iiif/2/' + image_id + '/full/843,/0/default.jpg' if row.get('is_public_domain') is True and re.fullmatch(r'[A-Za-z0-9-]+', image_id) else None
                add(row.get('title'), url, '作者: ' + str(row.get('artist_display') or '') + ' / 制作年代: ' + str(row.get('date_display') or '') + ' / 技法: ' + str(row.get('medium_display') or '') + ' / 所蔵館解説: ' + description,
                    image=image, license='CC0（画像）／解説はCC BY 4.0', credit='Art Institute of Chicago')
            else:
                image = row.get('images', {}).get('web', {}).get('url') if row.get('share_license_status') == 'CC0' else None
                add(row.get('title'), row.get('url', ''), '作者: ' + ', '.join(c.get('description', '') for c in row.get('creators', [])) + ' / 制作年代: ' + str(row.get('creation_date') or '') + ' / 技法: ' + str(row.get('technique') or '') + ' / 所蔵館解説: ' + description + ' / 豆知識: ' + str(row.get('did_you_know') or ''),
                    image=image, license='CC0', credit='The Cleveland Museum of Art')
    elif key == 'europepmc':
        for row in data.get('resultList', {}).get('result', [])[:24]:
            identity, src = str(row.get('id', '')), str(row.get('source', ''))
            if not re.fullmatch(r'[A-Za-z0-9_-]+', identity) or not re.fullmatch(r'[A-Z]+', src) or not row.get('abstractText'):continue
            if row.get('isRetracted') == 'Y':continue
            add(row.get('title'), 'https://europepmc.org/article/' + src + '/' + identity, '出版日: ' + str(row.get('firstPublicationDate') or '') + ' / 著者: ' + str(row.get('authorString') or '') + ' / 要旨: ' + row['abstractText'] + '。要旨の内容のみ。査読状態は個別確認。個別の医療判断にしない。')
    elif key == 'nasa':
        for row in data.get('collection', {}).get('items', [])[:24]:
            detail = (row.get('data') or [{}])[0]
            identity = detail.get('nasa_id', '')
            if not isinstance(identity, str) or not re.fullmatch(r'[A-Za-z0-9_.-]+', identity):continue
            credit = detail.get('secondary_creator') or detail.get('photographer') or detail.get('center') or ''
            # NASA/JPL等の明示creditがある資料だけ。第三者の権利表示は別途確認する。
            image = next((l.get('href') for l in row.get('links', []) if l.get('render') == 'image' and l.get('rel') == 'preview'), None) if 'NASA' in credit else None
            add(detail.get('title'), 'https://images.nasa.gov/details/' + quote(identity), '資料作成日: ' + str(detail.get('date_created') or '') + ' / NASA解説: ' + str(detail.get('description') or '') + ' / Credit: ' + credit,
                image=image, license='NASA media usage guidelines（creditを保持）', credit=credit)
    elif key == 'loc':
        if not isinstance(data, list) or not data:
            raise ValueError('LoC公式地図データの応答不正')
        # 標本全体は保存せず6時間ごとに8件だけ巡回。新着資料とは扱わない。
        start = ((int(now.timestamp()) // 21600) * 8) % len(data)
        for row in (data[start:] + data[:start])[:8]:
            url = row.get('Id', '')
            if isinstance(url, str) and url.startswith('http://www.loc.gov/item/'):
                url = 'https://' + url[len('http://'):]
            notes = row.get('Notes') or []
            locations = row.get('Location_text') or []
            add(row.get('Title'), url,
                'LoC公式Sanborn地図公開サンプル（100件の標本であり所蔵全体・新着ではない）。'
                + '資料年代: ' + str(row.get('Date') or '未記録')
                + ' / 地域: ' + ', '.join(str(v) for v in locations[:6])
                + ' / 書誌注記: ' + ' '.join(str(v) for v in notes[:8])
                + '。地図画像・全シートは未読。記載のない街並みや建物を見たように補わない。')
    elif key == 'worldbank':
        if not isinstance(data, list) or len(data) != 2 or not isinstance(data[1], list):raise ValueError('統計API応答不正')
        grouped = {}
        for row in data[1]:
            if row.get('value') is None:continue
            name = row.get('indicator', {}).get('value', '')
            code = row.get('indicator', {}).get('id', '')
            if not re.fullmatch(r'[A-Z0-9.]+', code):continue
            grouped.setdefault((code, name), []).append(str(row.get('country', {}).get('value', '')) + ' / ' + str(row.get('date', '')) + '年: ' + str(row['value']) + ' / 単位: ' + str(row.get('unit') or '指標定義を参照'))
        for (code, name), rows in grouped.items():
            add(name, 'https://data.worldbank.org/indicator/' + code, 'World Bank指標: ' + name + '。' + '。'.join(rows) + '。値の年と取得日を区別。未取得年や因果・順位を補わない。')
    elif key == 'gbif':
        for row in data.get('results', [])[:24]:
            identity = str(row.get('key', ''))
            if not identity.isdigit():continue
            # 観察者の氏名・詳細座標や希少種の細かな所在地は生成へ渡さない。
            add(row.get('scientificName') or row.get('species'), 'https://www.gbif.org/occurrence/' + identity, '学名: ' + str(row.get('scientificName') or '') + ' / 国: ' + str(row.get('country') or '') + ' / 記録日: ' + str(row.get('eventDate') or '') + ' / 記録種別: ' + str(row.get('basisOfRecord') or '') + '。観察・標本記録であり個体数や分布全体を示す統計ではない。単独の記録から増減・絶滅危惧・生息域拡大を断定しない。')
    elif key == 'nobel':
        for row in data.get('nobelPrizes', [])[:12]:
            year, category = str(row.get('awardYear', '')), row.get('category', {}).get('en', '')
            code = {'Physics':'physics','Chemistry':'chemistry','Physiology or Medicine':'medicine','Literature':'literature','Peace':'peace','Economic Sciences':'economic-sciences'}.get(category)
            if not year.isdigit() or not code:continue
            names = ', '.join(x.get('knownName', x.get('fullName', x.get('orgName', {}))).get('en', '') for x in row.get('laureates', []))
            reasons = '; '.join(dict.fromkeys(x.get('motivation', {}).get('en', '') for x in row.get('laureates', [])))
            add(year + ' ' + category, 'https://www.nobelprize.org/prizes/' + code + '/' + year + '/summary/', '受賞年: ' + year + ' / 受賞者: ' + names + ' / 受賞理由: ' + reasons + '。受賞年と発見年は同一とは限らない。受賞理由にない実験や因果を作らない。')
    elif key != 'estat':
        raise ValueError('未登録の公開API')
    return items[:8]


def image_candidate(source):
    """正規化済みの公式API画像を既存の画像選別へ渡す。本文との対応はAI判定を維持。"""
    from public_feeds import safe_url
    for key, hosts in IMAGE_HOSTS.items():
        if (source.get('id', '').startswith('feed-open-data-' + key + '-')
                and isinstance(source.get('imageURL'), str) and safe_url(source['imageURL'], hosts)
                and source.get('imageSourceURL') == source.get('url') and source.get('imageLicense')):
            return {'url': source['imageURL'], 'label': source.get('title', '') + ' / ' + source['imageLicense']}
    return None
