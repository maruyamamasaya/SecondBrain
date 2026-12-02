import sys
import json
import unittest
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import news_images as n
import media
import public_feeds


def selection_response(payload, timeout=25, selected=None, reason=''):
    return {'status': 'completed', 'output': [{'type': 'message', 'content': [
        {'type': 'output_text', 'text': json.dumps({'selected': [0] if selected is None else selected, 'secondReason': reason})}]}]}


class NewsImageTests(unittest.TestCase):
    def test_news_never_calls_generation_budget_or_s3_even_when_enabled(self):
        for actor in ({'name': 'ニュース担当'}, {'name': '公開情報の編集者'}, {'name': '公式情報担当'}, {'accountRole': 'groupOfficial'}, {'name': '気象・防災担当', 'publicFeedSourceIds': ['jma-weather']}):
            actor['generateImages'] = True
            for header in (False, True):
                table, s3, secrets, budget = [MagicMock() for _ in range(4)]
                result = media.prepare(actor, '本文', 'post', datetime.now(timezone.utc), table, s3, secrets,
                                       'bucket', 'secret', article_header=header, budget=budget)
                self.assertEqual(result, ([], 'source_only'))
                for dependency in (table, s3, secrets, budget):
                    self.assertEqual(dependency.mock_calls, [])

    def test_metadata_cdn_relative_url_and_failure_keep_sources(self):
        source = dict(id='web-one', url='https://openai.com/news/one', excerpt='本文')
        reader = MagicMock(return_value=[{'url': 'https://cdn.example.com/photo.jpg', 'label': 'グラフ'}])
        result = n.enrich([source], reader=reader, request=selection_response, model='test')
        self.assertEqual(result[0]['imageURL'], 'https://cdn.example.com/photo.jpg')
        self.assertNotIn('imageURL', source)
        reader.side_effect = TimeoutError()
        self.assertEqual(n.enrich([source], reader=reader, request=selection_response, model='test'), [source])
        reader.reset_mock()
        self.assertEqual(n.enrich([dict(source, url='https://unknown.example.com/a')], reader=reader)[0]['excerpt'], '本文')
        reader.assert_not_called()
        page = n.Metadata()
        page.feed('<meta name="twitter:image" content="/photo.jpg"><meta property="og:image" content="https://cdn.example.com/a.jpg?a=1&amp;b=2">')
        self.assertEqual(n.image_url(page.images['twitter:image'], source['url']), 'https://openai.com/photo.jpg')
        self.assertIn('&b=2', page.images['og:image'])

    def test_unsafe_image_urls_and_no_extra_fetch_when_feed_has_image(self):
        for value in ('http://example.com/i', 'https://127.0.0.1/a', 'https://[::1]/a', 'https://a.local/i', 'https://u:p@example.com/a', 'https://example.com:88/a', 'data:image/png,x', ''):
            self.assertIsNone(n.image_url(value), value)
        source = dict(id='feed-x', url='https://openai.com/a', imageURL='https://cdn.example.com/a.jpg')
        reader = MagicMock()
        self.assertEqual(n.enrich([source], reader=reader), [{**source, 'imageURL': None}])
        reader.assert_not_called()

    def test_article_fetch_rejects_redirects_and_limits_html(self):
        response = MagicMock()
        response.headers.get.return_value = 'text/html'
        response.headers.get_content_charset.return_value = 'utf-8'
        response.read.return_value = b'<meta property="og:image" content="/photo.jpg">'
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = response
        with patch.object(n, 'build_opener', return_value=opener):
            self.assertEqual(n.article_image('https://openai.com/a', {'openai.com'}), 'https://openai.com/photo.jpg')
            response.read.return_value = b'x' * (n.MAX_BYTES + 1)
            self.assertIsNone(n.article_image('https://openai.com/a', {'openai.com'}))
            self.assertIsNone(n.article_image('https://127.0.0.1/a', {'127.0.0.1'}))

    def test_rss_image_survives_parse(self):
        now = datetime.now(timezone.utc)
        source = dict(hosts=['example.com'], imageHosts=['cdn.example.com'], maxAgeSeconds=86400)
        xml = ('<rss xmlns:media="http://search.yahoo.com/mrss/"><channel><item><title>記事</title><link>https://example.com/a</link>'
               '<pubDate>' + now.isoformat() + '</pubDate><media:thumbnail url="https://cdn.example.com/a.jpg"/></item></channel></rss>').encode()
        self.assertEqual(public_feeds.parse(xml, source, now)[0]['imageURL'], 'https://cdn.example.com/a.jpg')

class ImageSelectionTests(unittest.TestCase):
    def setUp(self):
        self.sources = [dict(id=str(i), title='作品' + str(i), excerpt='記事の根拠', url='https://openai.com/news/' + str(i),
                             imageURL='https://cdn.example.com/old-ad.jpg') for i in range(3)]
        self.reader = lambda url, hosts: [{'url': url + '.jpg', 'label': '実作品'}]

    def run_selection(self, selected, reason='', actor=None):
        request = MagicMock(side_effect=lambda payload, timeout: selection_response(payload, timeout, selected, reason))
        result = n.enrich(self.sources, reader=self.reader, actor=actor, body='紹介する作品', request=request, model='test')
        return result, request

    def test_visual_api_receives_persona_policy_instructions_and_body(self):
        result, request = self.run_selection([0], actor={'name': '画家と展覧会ノート', 'imageSelectionInstructions': '作者と作品名が一致する絵画だけ'})
        payload = request.call_args.args[0]
        self.assertIn('出品作品の実画像', payload['instructions'])
        self.assertIn('作者と作品名が一致する絵画だけ', payload['instructions'])
        self.assertIn('紹介する作品', payload['input'][0]['content'][0]['text'])
        self.assertEqual(len([i for i in payload['input'][0]['content'] if i['type'] == 'input_image']), 3)
        self.assertEqual(sum(bool(s.get('imageURL')) for s in result), 1)
        self.assertIn('old-ad', self.sources[0]['imageURL'])
        _, normal = self.run_selection([])
        self.assertIn('写真・装飾的な挿絵は除外', normal.call_args.args[0]['instructions'])

    def test_second_requires_reason_and_invalid_output_is_rejected(self):
        for selected, reason, count in [([], '', 0), ([0], '', 1), ([0, 1], '', 1),
                ([0, 1], '別の重要な統計を裏付ける', 2), ([0, 1, 2], '三枚', 0),
                ([99], '', 0), ([True], '', 0), ([0, 0], '重複', 0)]:
            result, _ = self.run_selection(selected, reason)
            self.assertEqual(sum(bool(s.get('imageURL')) for s in result), count)

    def test_disabled_failure_and_untrusted_article_never_fall_back_to_cached_image(self):
        request = MagicMock(side_effect=TimeoutError())
        for actor in ({'imageSelectionPolicy': 'none'}, {}):
            result = n.enrich(self.sources, reader=self.reader, actor=actor, request=request, model='test')
            self.assertTrue(all(s['imageURL'] is None for s in result))
        self.assertEqual(request.call_count, 1)
        request.reset_mock()
        result = n.enrich([{**self.sources[0], 'url': 'https://unknown.example.com/article'}], reader=self.reader, request=request, model='test')
        request.assert_not_called()
        self.assertIsNone(result[0]['imageURL'])

    def test_candidates_exclude_ads_navigation_logos_and_tiny_images(self):
        parser = n.Candidates('https://openai.com/a')
        parser.feed('<aside><img src="/ad.jpg"></aside><div class="advert"><img src="/b.jpg"></div>'
                    '<img src="/logo.jpg"><img src="/c.jpg" alt="スポンサー">'
                    '<img src="/tiny.jpg" width="1"><img src="/painting.jpg" alt="作品名・作者">')
        self.assertEqual(parser.items, [{'url': 'https://openai.com/painting.jpg', 'label': '作品名・作者 '}])

    def test_only_www_alias_is_allowed_for_configured_article_domain(self):
        hosts = {'metmuseum.org'}
        for url in ('https://metmuseum.org/a', 'https://www.metmuseum.org/a'):
            self.assertTrue(n.article_host_allowed(url, hosts))
        for url in ('https://evil.metmuseum.org/a', 'https://metmuseum.org.evil.com/a',
                    'https://www.metmuseum.org.evil.com/a', 'https://127.0.0.1/a', 'http://www.metmuseum.org/a'):
            self.assertFalse(n.article_host_allowed(url, hosts))
        self.assertTrue(n.article_host_allowed('https://metmuseum.org/a', {'www.metmuseum.org'}))

    def test_met_collection_api_resolves_exact_public_domain_work(self):
        response = MagicMock()
        response.headers.get.return_value = 'application/json'
        item = {'objectID': 437881, 'isPublicDomain': True, 'primaryImageSmall': 'https://images.metmuseum.org/CRDImages/ep/web-large/DP353257.jpg',
                'title': 'Young Woman with a Water Pitcher', 'artistDisplayName': 'Johannes Vermeer', 'objectDate': 'ca. 1662'}
        response.read.return_value = json.dumps(item).encode()
        opener = MagicMock();opener.open.return_value.__enter__.return_value = response
        with patch.object(n, 'build_opener', return_value=opener):
            result = n.article_candidates('https://www.metmuseum.org/art/collection/search/437881?utm_source=openai', {'metmuseum.org'})
            self.assertEqual(result[0]['url'], item['primaryImageSmall'])
            self.assertIn('Johannes Vermeer', result[0]['label'])
            self.assertEqual(opener.open.call_args.args[0].full_url, 'https://collectionapi.metmuseum.org/public/collection/v1/objects/437881')
            for change in ({'objectID': 437882}, {'isPublicDomain': False}, {'primaryImageSmall': 'https://ads.example.com/a.jpg'}):
                response.read.return_value = json.dumps({**item, **change}).encode()
                self.assertEqual(n.article_candidates('https://www.metmuseum.org/art/collection/search/437881', {'metmuseum.org'}), [])
            opener.open.reset_mock()
            self.assertEqual(n.article_candidates('https://www.metmuseum.org/art/collection/search/437881', {'other.org'}), [])
            opener.open.assert_not_called()

    def test_settings_validation_preservation_and_clearing(self):
        from domain import source_settings, Invalid
        value = {'imageSelectionPolicy': 'artwork', 'imageSelectionInstructions': '作品の実画像だけ'}
        self.assertEqual(source_settings({}, value)['imageSelectionInstructions'], '作品の実画像だけ')
        self.assertEqual(source_settings({'imageSelectionInstructions': ''}, value)['imageSelectionInstructions'], '')
        self.assertEqual(source_settings({}, {'name': '絵画のよりみち'})['imageSelectionPolicy'], 'artwork')
        for value in ({'imageSelectionPolicy': 'unknown'}, {'imageSelectionInstructions': 'x' * 2001}, {'imageSelectionInstructions': None}):
            with self.assertRaises(Invalid):
                source_settings(value)

from moto import mock_aws
import test_backend as fixture
import service

@mock_aws
class NewsImageWorkerTests(unittest.TestCase):
    setUp = fixture.BackendTests.setUp
    tearDown = fixture.BackendTests.tearDown
    request = fixture.BackendTests.request
    app_request = fixture.BackendTests.app_request
    prepare = fixture.BackendTests.prepare

    def test_worker_passes_individual_image_settings_to_visual_api(self):
        self.prepare()
        self.table.update_item(Key={'pk': 'PERSONAS', 'sk': self.actor_id},
            UpdateExpression='SET imageSelectionPolicy = :policy, imageSelectionInstructions = :instructions',
            ExpressionAttributeValues={':policy': 'artwork', ':instructions': '作者・作品の一致を確認'})
        reference = dict(id='web-art', sha256='hash', title='絵画', excerpt='所蔵作品', url='https://openai.com/news/one')
        candidate = {'url': 'https://cdn.example.com/painting.jpg', 'label': '絵画'}
        with patch.object(service, 'search_specialty', return_value=([reference], {})), patch.object(service, 'call_openai', return_value=('作品を紹介します。', {})), patch.object(n, 'article_candidates', return_value=[candidate]), patch.object(service, 'request_openai', side_effect=selection_response) as api:
            self.assertEqual(service.worker({'scheduledAt': self.now.isoformat()}, None)['state'], 'posted')
        self.assertIn('作者・作品の一致を確認', api.call_args.args[0]['instructions'])
        self.assertEqual(self.request('GET', '/v1/posts')[1]['items'][0]['sources'][0]['imageURL'], candidate['url'])

    def test_sourced_post_preserves_reference_and_never_generates(self):
        self.prepare()
        reference = dict(id='web-news', sha256='hash', title='実際の記事', excerpt='確認済み',
                         url='https://openai.com/news/one', imageURL='https://cdn.example.com/photo.jpg')
        with patch.object(service, 'search_specialty', return_value=([reference], {})), patch.object(service, 'call_openai', return_value=('記事を紹介します。', {})), patch.object(media, 'prepare') as generate, patch.object(n, 'article_candidates', return_value=[]):
            self.assertEqual(service.worker({'scheduledAt': self.now.isoformat()}, None)['state'], 'posted')
        generate.assert_not_called()
        post = self.request('GET', '/v1/posts')[1]['items'][0]
        self.assertEqual(post['sources'], [{**reference, 'imageURL': None}])
        self.assertEqual(post['imageState'], 'source_only')
        self.assertEqual(post['images'], [])
        self.assertIsNone(service.get('POST_MEDIA', post['id']))
        self.assertIsNone(service.get('SYSTEM', 'IMAGE_BUDGET'))

class NewsGenerationHardStopTests(unittest.TestCase):
    def test_editorial_and_explicit_disable_cannot_generate_even_blog_headers(self):
        for actor in ({'accountRole': 'editorial', 'name': '文化担当', 'generateImages': True},
                      {'name': 'ミオ', 'generateImages': False}):
            for header in (True, False):
                table, s3, secrets, budget = [MagicMock() for _ in range(4)]
                with patch.object(media, 'generate') as generated:
                    result, state = media.prepare(actor, '本文', 'post', datetime.now(timezone.utc),
                        table, s3, secrets, 'bucket', 'secret', article_header=header, budget=budget)
                self.assertEqual(result, [])
                generated.assert_not_called()
                for dependency in (table, s3, secrets, budget):
                    self.assertEqual(dependency.mock_calls, [])
