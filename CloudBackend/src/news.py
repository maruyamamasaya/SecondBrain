"""公式サイトだけを共有取得する。検索API・記事全文保存・任意URL取得はしない。"""
import hashlib
import re
from datetime import datetime, timedelta
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

SOURCE = 'Mrs. GREEN APPLE'
INDEX = 'https://mrsgreenapple.com/news/list/1/2/'
INTERVAL = 21600
MAX_DETAILS = 3
MAX_BYTES = 600_000


def allowed(url):
    p = urlparse(url)
    return p.scheme == 'https' and p.netloc == 'mrsgreenapple.com' and not p.query and not p.fragment and (p.path == '/news/list/1/2/' or re.fullmatch(r'/news/detail/[0-9]+', p.path))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('公式ページの転送先は自動取得しません')


def fetch(url):
    if not allowed(url):
        raise ValueError('取得先が許可されていません')
    request = Request(url, headers={'User-Agent': 'SecondBrain-PersonalNews/1.0', 'Accept-Encoding': 'identity'})
    with build_opener(NoRedirect()).open(request, timeout=4) as response:
        if 'text/html' not in response.headers.get('Content-Type', ''):
            raise ValueError('HTMLではないため取得を停止しました')
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError('公式ページの取得上限を超えました')
    return data.decode('utf-8')


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = set()
        self.title = self.description = self.date = self.image = ''
        self.labels = {}
        self.anchor = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a':
            url = urljoin(INDEX, attrs.get('href', ''))
            if allowed(url) and '/detail/' in url:
                self.links.add(url)
                self.anchor = url
        if tag == 'meta':
            key = attrs.get('property')
            if key == 'og:title': self.title = attrs.get('content', '')
            if key == 'og:description': self.description = attrs.get('content', '')
            if key == 'og:image': self.image = attrs.get('content', '')
        if tag == 'time' and not self.date:
            self.date = attrs.get('datetime', '')

    def handle_data(self, data):
        if self.anchor:
            self.labels[self.anchor] = self.labels.get(self.anchor, '') + data

    def handle_endtag(self, tag):
        if tag == 'a':
            self.anchor = None


def article(url, html, now):
    page = Page(); page.feed(html)
    try:
        published = datetime.strptime(page.date, '%Y.%m.%d').date()
    except ValueError:
        raise ValueError('発表日を確認できません') from None
    # 過去14日以内の発表だけをニュース候補にする。イベント開催日とは分ける。
    if not now.date() - timedelta(days=14) <= published <= now.date():
        return None
    title = ' '.join(page.title.split())[:200]
    excerpt = ' '.join(page.description.split())[:1200]
    if not allowed(url) or not title or not excerpt:
        raise ValueError('記事情報を確認できません')
    digest = hashlib.sha256((title + excerpt).encode()).hexdigest()
    image = urljoin(url, page.image) if page.image else ''
    parsed = urlparse(image)
    image = image if parsed.scheme == 'https' and parsed.netloc == 'mrsgreenapple.com' and len(image) <= 2000 else None
    return {'imageURL': image, 'id': url.rsplit('/', 1)[-1], 'source': SOURCE, 'url': url, 'title': title,
            'excerpt': excerpt, 'publishedAt': published.isoformat(), 'sha256': digest}


def collect(now, reader=fetch):
    page = Page(); page.feed(reader(INDEX))
    # 固定表示の古い告知ではなく、新しい記事IDから最大3件を確認する。
    ordered = sorted(page.links, key=lambda u: int(u.rsplit('/', 1)[-1]), reverse=True)
    links = ordered[:MAX_DETAILS]
    corrections = [u for u in ordered if re.search('中止|延期|見合わせ|訂正|変更', page.labels.get(u, ''))]
    if corrections and corrections[0] not in links:
        links = links[:MAX_DETAILS - 1] + [corrections[0]]
    if not links:
        raise ValueError('公式一覧の構造を確認できません')
    items = [article(url, reader(url), now) for url in links]
    return [item for item in items if item is not None]
