import json
import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from moto import mock_aws
import service
import source_exploration as e
import mio_agent
import domain_workflow as w
from domain import Invalid
import test_backend as backend


class ParserTests(unittest.TestCase):
    def test_public_query_validation_and_fixed_endpoints(self):
        for provider, query in [('bad', 'test'), ('ndl', ''), ('ndl', 'a' * 101), ('wikipedia', '\nsecret')]:
            with self.assertRaises(Invalid): e.endpoint(provider, query)
        url = e.endpoint('ndl', '民藝" OR anywhere="秘密')
        query = parse_qs(urlsplit(url).query)['query'][0]
        self.assertEqual(query, 'anywhere="民藝\\" OR anywhere=\\"秘密"')
        self.assertEqual(urlsplit(e.endpoint('crossref', 'https://127.0.0.1/')).hostname, 'api.crossref.org')

    def test_wikipedia_snippet_is_secondary_and_not_a_new_publication(self):
        raw = json.dumps({'query': {'search': [{'title': '民藝', 'snippet': '<span>工芸</span>'}]}}).encode()
        source = e.parse('wikipedia', raw)[0]
        self.assertNotIn('<span>', source['excerpt'])
        self.assertIn('二次資料', source['excerpt'])
        self.assertNotIn('publishedAt', source)
        self.assertTrue(source['url'].startswith('https://ja.wikipedia.org/wiki/'))

    def test_crossref_uses_doi_and_does_not_claim_research_results(self):
        raw = json.dumps({'status': 'ok', 'message': {'items': [
            {'DOI': '10.1234/example', 'title': ['Memory'], 'URL': 'https://evil.example/',
             'published': {'date-parts': [[1995]]}, 'abstract': 'unverified findings'},
            {'DOI': 'bad', 'title': ['bad']}]}}).encode()
        sources = e.parse('crossref', raw)
        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0]['url'], 'https://doi.org/10.1234/example')
        self.assertIn('1995', sources[0]['excerpt'])
        self.assertNotIn('unverified findings', sources[0]['excerpt'])
        self.assertIn('未確認', sources[0]['excerpt'])

    def test_ndl_accepts_old_books_but_blocks_entities_and_foreign_urls(self):
        raw = b'''<searchRetrieveResponse xmlns:n="http://ndl.go.jp/dcndl/terms/" xmlns:r="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:d="http://purl.org/dc/terms/">
        <n:BibResource r:about="https://ndlsearch.ndl.go.jp/books/R100"><d:title>Art</d:title><d:date>1930</d:date></n:BibResource>
        <n:BibResource r:about="https://evil.example/x"><d:title>bad</d:title></n:BibResource></searchRetrieveResponse>'''
        sources = e.parse('ndl', raw)
        self.assertEqual(len(sources), 1)
        self.assertIn('1930', sources[0]['excerpt'])
        for bad in [b'<!DOCTYPE x><x/>', b'<searchRetrieveResponse><diagnostic/></searchRetrieveResponse>']:
            with self.assertRaises(ValueError): e.parse('ndl', bad)


@mock_aws
class SearchTests(unittest.TestCase):
    setUp = backend.BackendTests.setUp
    tearDown = backend.BackendTests.tearDown
    request = backend.BackendTests.request

    def test_cache_failure_backoff_and_no_ai_call(self):
        raw = b'{"query":{"search":[]}}'
        with patch.object(e, 'fetch', return_value=raw) as fetch, patch.object(service, 'request_openai') as ai:
            result = e.search(service, 'wikipedia', 'test')
            self.assertEqual(result['state'], 'completed')
            self.assertTrue(e.search(service, 'wikipedia', 'test')['cached'])
            self.assertEqual(fetch.call_count, 1)
            ai.assert_not_called()
        with patch.object(e, 'fetch', side_effect=TimeoutError()) as fetch:
            self.assertEqual(e.search(service, 'ndl', '別の検索')['state'], 'unavailable')
            self.assertTrue(e.search(service, 'ndl', '別の検索')['cached'])
            self.assertEqual(fetch.call_count, 1)

    def test_pending_lease_prevents_simultaneous_fetch(self):
        def fetch(provider, query):
            pending = e.search(service, provider, query)
            self.assertEqual(pending['state'], 'running')
            return b'{"query":{"search":[]}}'
        with patch.object(e, 'fetch', side_effect=fetch) as call:
            self.assertEqual(e.search(service, 'wikipedia', '同時検索')['state'], 'completed')
            self.assertEqual(call.call_count, 1)

    def test_mio_tool_validates_identity_and_arguments(self):
        actor = {'id': mio_agent.ACTOR_ID, 'enabled': True}
        with patch.object(e, 'search', return_value={'sources': []}) as search:
            mio_agent.execute(service, actor, 'explore_public_sources', {'provider': 'ndl', 'query': '民藝'})
            search.assert_called_once_with(service, 'ndl', '民藝')
            with self.assertRaises(Invalid):
                mio_agent.execute(service, {'id': 'other'}, 'explore_public_sources', {'provider': 'ndl', 'query': '民藝'})
            with self.assertRaises(Invalid):
                mio_agent.execute(service, actor, 'explore_public_sources', {'provider': 'ndl', 'query': '民藝', 'url': 'https://evil.example'})

    def test_exploration_endpoint_requires_owner_admin_and_valid_domain(self):
        with patch.object(e, 'search', return_value={'state': 'completed', 'sources': []}) as search:
            response = self.request('POST', '/v1/domains/culture/explore', {'provider': 'ndl', 'query': '民藝'})
            self.assertEqual(response[0], 200)
            self.assertEqual(self.request('POST', '/v1/domains/other/explore', {'provider': 'ndl', 'query': '民藝'})[0], 400)
            self.assertEqual(self.request('POST', '/v1/domains/culture/explore', {'provider': 'ndl', 'query': '民藝'}, subject='other')[0], 403)
            search.assert_called_once()
