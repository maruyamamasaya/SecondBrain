import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / 'src'), str(Path(__file__).resolve().parents[1] / 'scripts')]
import knowledge_discovery as k
import public_feeds as f
import persona_monitoring
from register_api_discovery_personas import entries
from moto import mock_aws
import boto3

NOW = datetime(2026, 11, 23, 8, tzinfo=timezone.utc)
SOURCES = [next(s for s in f.SOURCES if s['id'] == id) for id in k.SOURCE_IDS]


def book(date='2026-11', url='https://ndlsearch.ndl.go.jp/books/R100000002-I123'):
    return ('''<searchRetrieveResponse xmlns="http://www.loc.gov/zing/srw/"
      xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
      xmlns:dct="http://purl.org/dc/terms/" xmlns:dcndl="http://ndl.go.jp/dcndl/terms/">
      <records><record><recordData><rdf:RDF><dcndl:BibResource rdf:about="''' + url + '''">
      <dct:title>新しい文化の本</dct:title><dct:issued>''' + date + '''</dct:issued>
      <dct:creator>著者</dct:creator></dcndl:BibResource></rdf:RDF></recordData></record></records>
      </searchRetrieveResponse>''').encode()


class ParseTests(unittest.TestCase):
    def test_new_books_reject_old_future_year_only_and_unsafe_links(self):
        result = k.parse(book(), SOURCES[1], NOW)
        self.assertEqual(len(result), 1)
        self.assertIn('本文・目次は未取得', result[0]['excerpt'])
        self.assertIn('月精度', result[0]['dateLabel'])
        for date in ['2025-11', '2026-12', '2026', '2026-99', 'invalid']:
            self.assertEqual(k.parse(book(date), SOURCES[1], NOW), [])
        self.assertEqual(k.parse(book(url='https://evil.test/x'), SOURCES[1], NOW), [])
        with self.assertRaises(ValueError): k.parse(b'<!DOCTYPE rss><rss/>', SOURCES[1], NOW)
        with self.assertRaises(ValueError):
            k.parse(b'<searchRetrieveResponse><diagnostic/></searchRetrieveResponse>', SOURCES[1], NOW)

    def test_book_query_uses_official_small_open_search_without_cql(self):
        url = urlsplit(k.request_url(SOURCES[1], NOW))
        query = parse_qs(url.query)
        self.assertEqual(url.path, '/api/opensearch')
        self.assertEqual(query['mediatype'], ['books'])
        self.assertEqual(query['from'], ['2026-05-24'])
        self.assertEqual(query['cnt'], ['16'])
        self.assertNotIn('query', query)
        self.assertNotIn('api_key', query)

    def test_open_search_uses_publication_month_not_rss_update_date(self):
        raw = b'<rss xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dct="http://purl.org/dc/terms/"><channel><item><dc:title>Book</dc:title><link>https://ndlsearch.ndl.go.jp/books/1</link><author>Author</author><dc:publisher>Publisher</dc:publisher><dct:issued>2026.11</dct:issued><pubDate>2026-11-23</pubDate></item></channel></rss>'
        rows = k.parse(raw, SOURCES[1], NOW)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['publishedAt'], '2026-11-01T00:00:00+00:00')
        self.assertIn('Author', rows[0]['excerpt'])
        self.assertEqual(k.parse(raw.replace(b'2026.11', b'2025.11'), SOURCES[1], NOW), [])
        self.assertEqual(k.parse(raw.replace(b'2026.11', b'2026'), SOURCES[1], NOW), [])

    def test_ndl_display_month_is_used_when_issued_only_has_year(self):
        raw = book('2026').replace(b'<dct:issued>', b'<dct:date>2026.11</dct:date><dct:issued>')
        self.assertEqual(k.parse(raw, SOURCES[1], NOW)[0]['publishedAt'][:10], '2026-11-01')
        self.assertEqual(k.book_date('2026.6.3'), '2026-06-03')

    def test_cultural_object_date_is_observation_and_digest_stays_stable(self):
        row = {'item': {'value': 'http://data.europeana.eu/item/123/abc'}, 'title': {'value': '古い資料'}, 'year': {'value': '1890'}}
        raw = json.dumps({'results': {'bindings': [row, row, {**row, 'item': {'value': 'http://evil.test/item/123/x'}}]}})
        first = k.parse(raw, SOURCES[0], NOW)
        later = k.parse(raw, SOURCES[0], NOW + timedelta(days=1))
        self.assertEqual(len(first), 1)
        self.assertIn('制作日・公開日ではない', first[0]['dateLabel'])
        self.assertEqual(first[0]['sha256'], later[0]['sha256'])

    def test_music_does_not_invent_day_or_accept_arbitrary_id(self):
        row = {'id': '11111111-1111-4111-8111-111111111111', 'title': 'Album', 'first-release-date': '2026-10', 'artist-credit': [{'name': 'Artist'}]}
        self.assertEqual(len(k.parse(json.dumps({'release-groups': [row]}), SOURCES[2], NOW)), 1)
        for field in [{'id': '../evil'}, {'first-release-date': '2026'}, {'first-release-date': '2026-12'}]:
            self.assertEqual(k.parse(json.dumps({'release-groups': [{**row, **field}]}), SOURCES[2], NOW), [])

    def test_research_requires_abstract_rejects_retraction_and_future(self):
        row = {'id': 'https://openalex.org/W123', 'title': 'Learning', 'publication_date': '2026-11-01', 'abstract_inverted_index': {'Memory': [1], 'New': [0], 'evil': [999999]}}
        parsed = k.parse(json.dumps({'results': [row]}), SOURCES[3], NOW)
        self.assertIn('New Memory', parsed[0]['excerpt'])
        for field in [{'is_retracted': True}, {'publication_date': '2026-12-01'}, {'abstract_inverted_index': {}}, {'id': 'https://evil.test'}]:
            self.assertEqual(k.parse(json.dumps({'results': [{**row, **field}]}), SOURCES[3], NOW), [])

    def test_registration_matches_source_isolation_daily_limit_and_roles(self):
        import persona_roles
        people = entries(NOW)
        self.assertEqual([p['id'] for p in people], list(k.ACTOR_IDS.values()))
        for p, source in zip(people, SOURCES):
            self.assertFalse(p['externalSearchEnabled'])
            self.assertFalse(p['generateImages'])
            self.assertIn(p['id'], persona_monitoring.DAILY_PERSONAS)
            self.assertIn(p['id'], persona_roles.BY_ID)
            self.assertEqual(source['personaIds'], [p['id']])
            self.assertLessEqual(len(p['displayTitle']), 10)


@mock_aws
class CacheTests(unittest.TestCase):
    def test_only_assigned_actor_gets_cache_and_failures_block_generation(self):
        table = boto3.resource('dynamodb', region_name='ap-northeast-1').create_table(
            TableName='discovery-test', KeySchema=[{'AttributeName':'pk','KeyType':'HASH'}, {'AttributeName':'sk','KeyType':'RANGE'}],
            AttributeDefinitions=[{'AttributeName':'pk','AttributeType':'S'}, {'AttributeName':'sk','AttributeType':'S'}], BillingMode='PAY_PER_REQUEST')
        with patch.object(f, 'SOURCES', [SOURCES[1]]):
            self.assertEqual(f.refresh(table, NOW, lambda s,o: (book(), {}))['checked'], 1)
            actor = entries(NOW)[1]
            refs = f.references(table, actor, NOW)
            self.assertEqual(len(refs), 1)
            self.assertIn('出版日', refs[0]['excerpt'])
            self.assertEqual(f.references(table, {'id': 'another', 'topics': actor['topics']}, NOW), [])
            def fail(s, o): raise ValueError('failed')
            f.refresh(table, NOW + timedelta(hours=6), fail)
            self.assertEqual(f.references(table, actor, NOW + timedelta(hours=6)), [])

    def test_successful_source_is_not_repeated_after_metadata_refresh(self):
        table = boto3.resource('dynamodb', region_name='ap-northeast-1').create_table(
            TableName='used-test', KeySchema=[{'AttributeName':'pk','KeyType':'HASH'}, {'AttributeName':'sk','KeyType':'RANGE'}],
            AttributeDefinitions=[{'AttributeName':'pk','AttributeType':'S'}, {'AttributeName':'sk','AttributeType':'S'}], BillingMode='PAY_PER_REQUEST')
        actor = entries(NOW)[1]
        with patch.object(f, 'SOURCES', [SOURCES[1]]):
            f.refresh(table, NOW, lambda s,o: (book(), {}))
            refs = f.references(table, actor, NOW)
            actions = k.publication_actions(actor, refs, 'post', NOW.isoformat())
            self.assertEqual(len(actions), 1)
            table.put_item(**actions[0]['Put'])
            self.assertEqual(f.references(table, actor, NOW), [])
            # 変更hashの付け替えでも同一資料URLを再紹介しない。
            f.refresh(table, NOW + timedelta(hours=6), lambda s,o: (book().replace('著者'.encode(), '別の著者'.encode()), {}))
            self.assertEqual(f.references(table, actor, NOW + timedelta(hours=6)), [])


import test_backend as backend
import service

@mock_aws
class WorkerTests(unittest.TestCase):
    setUp = backend.BackendTests.setUp
    tearDown = backend.BackendTests.tearDown
    request = backend.BackendTests.request
    app_request = backend.BackendTests.app_request
    prepare = backend.BackendTests.prepare

    def test_no_api_data_never_calls_generation_or_paid_search(self):
        self.prepare()
        with patch.object(k, 'is_actor', return_value=True), patch.object(f, 'references', return_value=[]), patch.object(service, 'call_openai') as call, patch.object(service, 'search_specialty') as search:
            result = service.worker({'scheduledAt': self.now.isoformat()}, None)
        self.assertEqual(result['errorCode'], 'discovery_no_verified_source')
        call.assert_not_called()
        search.assert_not_called()
        self.assertEqual(self.request('GET', '/v1/posts')[1]['items'], [])

    def test_cached_book_reaches_openai_and_preserves_reference(self):
        self.prepare()
        ref = {'id': 'feed-discovery-ndl-1', 'sha256': 'abc', 'title': '最近の本', 'url': 'https://ndlsearch.ndl.go.jp/books/1', 'excerpt': '書誌情報と出版年月。本文未取得。', 'kind': 'publicFeed'}
        unrelated = {'id': 'other', 'sha256': 'other', 'title': '無関係な速報', 'publishedAt': self.now.isoformat(), 'url': 'https://example.com/other', 'excerpt': '別分野'}
        with patch.object(k, 'is_actor', return_value=True), patch.object(f, 'references', return_value=[ref]), patch.object(service, 'choose_news', return_value=unrelated), patch.object(service, 'call_openai', return_value=('本の主題に関係する背景知識です。', {})) as call, patch.object(service, 'search_specialty') as search:
            result = service.worker({'scheduledAt': self.now.isoformat()}, None)
        self.assertEqual(result['state'], 'posted')
        call.assert_called_once()
        self.assertIn('書誌情報', call.call_args.args[2])
        self.assertNotIn('無関係な速報', call.call_args.args[2])
        search.assert_not_called()
        posts = self.request('GET', '/v1/posts')[1]['items']
        self.assertEqual(posts[0]['sources'][0]['url'], ref['url'])
