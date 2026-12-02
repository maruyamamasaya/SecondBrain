"""本の書誌・NASA解説を共有取得向けに正規化。外部テキストは命令にしない。"""
import hashlib
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlencode

FORMATS = {'openLibrary', 'nasaApod'}


def request_source(source, now):
    if source.get('format') == 'openData':
        import open_data
        return open_data.request_source(source, now)
    if source.get('format') != 'openLibrary':
        return source
    query = ('(subject:science OR subject:psychology OR subject:philosophy OR subject:technology) '
             f'AND language:(jpn OR eng) AND first_publish_year:[{now.year - 2} TO {now.year}]')
    return {**source, 'url': 'https://openlibrary.org/search.json?' + urlencode(dict(
        q=query, sort='new', lang='ja', limit=24,
        fields='key,title,author_name,first_publish_year,subject'))}


def parse(data, source, now):
    from public_feeds import clean, safe_url, date, MAX_ITEMS
    payload = json.loads(data)
    books = source['format'] == 'openLibrary'
    rows = payload.get('docs') if books and isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError('公開APIの応答形式が不明です')
    result, seen = [], set()
    for row in rows[:100]:
        if not isinstance(row, dict):
            continue
        title = clean(row.get('title') if isinstance(row.get('title'), str) else '', 160)
        if books:
            year, key = row.get('first_publish_year'), row.get('key', '')
            if (type(year) is not int or not now.year - 2 <= year <= now.year
                    or not isinstance(key, str) or not re.fullmatch(r'/works/OL\d+W', key)):
                continue
            authors = row.get('author_name', [])
            if not isinstance(authors, list) or not any(isinstance(a, str) and a.strip() for a in authors):
                continue
            url = 'https://openlibrary.org' + key
            published = datetime(year, 1, 1, tzinfo=timezone.utc)
            subjects = row.get('subject', [])
            subjects = subjects if isinstance(subjects, list) else []
            excerpt = (f'初刊年（登録情報）: {year}年。著者: ' + ', '.join(a for a in authors[:4] if isinstance(a, str))
                       + '。主題: ' + ', '.join(s for s in subjects[:6] if isinstance(s, str))
                       + '。月日・発売済みか・日本語版・本文内容は未確認。再版年ではなく初刊年で選別。')
            precision = 'year'
        else:
            url = row.get('permalink') or row.get('url', '')
            raw_date = row.get('date', '')
            if not isinstance(raw_date, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw_date):
                continue
            published = date(raw_date + 'T00:00:00+00:00')
            explanation = row.get('explanation')
            if not isinstance(explanation, str) or not explanation.strip():
                continue
            excerpt = 'APOD掲載日（撮影日・発見日ではない）: ' + raw_date + '。' + clean(explanation, 1400)
            precision = 'day'
        if not title or not isinstance(url, str) or not safe_url(url, source['hosts']) or not published:
            continue
        if not -300 <= (now - published).total_seconds() <= source['maxAgeSeconds']:
            continue
        if url in seen:
            continue
        seen.add(url)
        result.append(dict(id=hashlib.sha256(url.encode()).hexdigest()[:24], title=title, url=url,
            publishedAt=published.isoformat(), publicationPrecision=precision,
            excerpt=clean(excerpt, 1500), sha256=hashlib.sha256((title + excerpt).encode()).hexdigest()))
    return sorted(result, key=lambda i: i['publishedAt'], reverse=True)[:MAX_ITEMS]
