"""公式告知一覧の限定アダプター。日付精度と初見を区別し、初回の過去告知を速報にしない。"""
import hashlib
import re
from datetime import datetime, timedelta
from html import unescape
from urllib.parse import urljoin
from domain import JST


def plain(value):
    value = re.sub(r'<(?:script|style)\b[^>]*>.*?</(?:script|style)>', '', value, flags=re.S | re.I)
    return re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]*>', '', value))).strip()


def parse(data, source, now):
    import public_feeds
    text = data.decode('utf-8-sig')
    recall = source['format'] == 'recallHtml'
    blocks = re.findall(r'<tr\b[^>]*>(.*?)</tr>', text, re.S | re.I) if recall else re.findall(r'<li\b[^>]*>(.*?)</li>', text, re.S | re.I)
    result, structural, seen = [], 0, set()
    for block in blocks:
        if recall:
            title_match = re.search(r'<a\b[^>]*href=["\']([^"\']*detail\.php[^"\']*)["\'][^>]*>(.*?)</a>', block, re.S | re.I)
        else:
            title_match = re.search(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', block, re.S | re.I)
        date_match = re.search(r'(20\d\d)[年/.-](\d{1,2})[月/.-](\d{1,2})', plain(block))
        if not title_match or not date_match:
            continue
        url = urljoin(source['url'], unescape(title_match[1]))
        if not public_feeds.safe_url(url, source['hosts']):
            continue
        try:
            published = datetime(*(int(v) for v in date_match.groups()), tzinfo=JST)
        except ValueError:
            continue
        structural += 1
        if not timedelta(0) <= now - published <= timedelta(seconds=source['maxAgeSeconds']):
            continue
        title = plain(title_match[2])
        title = re.sub(r'^20\d\d年\d{1,2}月\d{1,2}日[（(][^）)]*[）)]\s*', '', title)
        title = re.sub(r'\s*お知らせ$', '', title) if not recall else title
        if not title or url in seen:
            continue
        seen.add(url)
        excerpt = ('リコール対象: ' if recall else '公式告知: ') + plain(block)
        digest = hashlib.sha256((title + '\n' + published.isoformat()).encode()).hexdigest()
        result.append({'id': hashlib.sha256(url.encode()).hexdigest()[:24], 'sha256': digest,
            'title': title[:160], 'url': url, 'excerpt': excerpt[:320],
            'publishedAt': published.isoformat(), 'publicationPrecision': 'day'})
    if not structural:
        raise ValueError('公式一覧の構造を確認できませんでした')
    return sorted(result, key=lambda x:x['publishedAt'], reverse=True)[:8]


def observations(items, old, now):
    previous = {i['id']:i for i in old.get('items', [])}
    first = 'checkedEpoch' not in old
    for item in items:
        if item.get('publicationPrecision') != 'day':
            continue
        before = previous.get(item['id'])
        if before and before.get('sha256') == item['sha256']:
            item['observedAt'] = before.get('observedAt')
        elif not first:
            item['observedAt'] = now.isoformat()
        else:
            item['observedAt'] = None
    return items
