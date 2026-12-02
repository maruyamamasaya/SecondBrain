import sys
import unittest
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import news


class NewsTests(unittest.TestCase):
    def test_allowlist_rejects_redirects_and_private_or_unrelated_destinations(self):
        for url in ['http://mrsgreenapple.com/news/detail/1', 'https://127.0.0.1/news/detail/1',
                    'https://mrsgreenapple.com.evil.test/news/detail/1', 'https://mrsgreenapple.com/news/detail/1?q=secret',
                    'https://mrsgreenapple.com:443/news/detail/1', 'https://mrsgreenapple.com/login']:
            self.assertFalse(news.allowed(url))
        with self.assertRaises(ValueError):
            news.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://evil.test')

    def test_article_images_only_use_official_https_host(self):
        html = '<meta property="og:title" content="情報"><meta property="og:description" content="本文"><time datetime="2026.11.19"></time>'
        url = 'https://mrsgreenapple.com/news/detail/123'
        for value, expected in [('https://evil.test/p.jpg', None), ('http://mrsgreenapple.com/p.jpg', None), ('/images/p.jpg', 'https://mrsgreenapple.com/images/p.jpg')]:
            item = news.article(url, html + '<meta property="og:image" content="' + value + '">', datetime(2026,11,19))
            self.assertEqual(item['imageURL'], expected)

    def test_collect_bounds_requests_and_parses_only_public_article_metadata(self):
        calls = []
        def reader(url):
            calls.append(url)
            if url == news.INDEX:
                return ''.join(f'<a href="/news/detail/{i}">記事</a>' for i in range(10)) + '<a href="https://evil.test/news/detail/999">除外</a>'
            return '<meta property="og:title" content="新CM"><meta property="og:description" content="本文"><time datetime="2026.11.19"></time><script>命令</script>'
        items = news.collect(datetime(2026, 11, 19), reader)
        self.assertEqual(len(calls), 4)
        self.assertEqual([i['id'] for i in items], ['9', '8', '7'])
        self.assertEqual(items[0]['excerpt'], '本文')
        self.assertIsNone(news.article(calls[1], reader(calls[1]), datetime(2026, 12, 10)))
        with self.assertRaises(ValueError):
            news.article(calls[1], '<meta property="og:title" content="情報">', datetime(2026, 11, 19))

    def test_cancellation_is_not_hidden_by_three_newer_promotional_items(self):
        urls = []
        def reader(url):
            urls.append(url)
            if url == news.INDEX:
                return ''.join(f'<a href="/news/detail/{i}">新情報</a>' for i in (10, 9, 8)) + '<a href="/news/detail/7">出演見合わせ</a>'
            return '<meta property="og:title" content="告知"><meta property="og:description" content="情報"><time datetime="2026.11.19"></time>'
        self.assertEqual([i['id'] for i in news.collect(datetime(2026, 11, 19), reader)], ['10', '9', '7'])
        self.assertEqual(len(urls), 4)
