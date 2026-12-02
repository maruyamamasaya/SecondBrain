import json
import sys
import unittest
from pathlib import Path
from datetime import timedelta
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from moto import mock_aws
import test_backend as backend
import service
import source_evidence as evidence
import open_data
from domain import Invalid
from monthly_budget import BudgetStopped


@mock_aws
class EvidenceTests(unittest.TestCase):
    setUp = backend.BackendTests.setUp
    tearDown = backend.BackendTests.tearDown

    def actor(self):
        return {'id':'ordinary', 'name':'private-name', 'instructions':'private-instruction',
            'externalSearchEnabled':True, 'externalSearchTopics':'公開の科学研究', 'externalSearchDomains':['example.org']}

    def sources(self):
        return [{'id':'feed-test-one', 'kind':'publicFeed', 'title':'公開研究の見出し', 'excerpt':'date\nTitle\nhttps://example.org/\n'}]

    def response(self):
        return {'output':[{'type':'web_search_call','status':'completed'}, {'type':'message', 'content':[{'type':'output_text', 'text':'研究で確認した具体的な事実です。',
            'annotations':[{'type':'url_citation', 'url':'https://example.org/research', 'title':'Official research'}]}]}], 'usage':{'input_tokens':10,'output_tokens':20}}

    def test_only_thin_web_enabled_feed_uses_optional_research(self):
        actor, sources = self.actor(), self.sources()
        self.assertTrue(evidence.needs_research(actor, sources))
        self.assertFalse(evidence.needs_research({**actor,'externalSearchEnabled':False}, sources))
        self.assertFalse(evidence.needs_research({**actor,'externalSearchMode':'youtube'}, sources))
        self.assertFalse(evidence.needs_research({**actor,'id':open_data.ACTOR_IDS['loc']}, sources))
        self.assertFalse(evidence.needs_research(actor, [{**sources[0],'excerpt':sources[0]['excerpt']+'具体的な説明'*100}]))

    def test_one_bounded_public_search_is_shared_without_double_usage_or_private_input(self):
        with patch.object(service, 'request_openai', return_value=self.response()) as request:
            refs, usage = evidence.supplement(service, self.actor(), 'test-model', self.now, self.sources())
            cached, cached_usage = evidence.supplement(service, self.actor(), 'test-model', self.now+timedelta(hours=5), self.sources())
        request.assert_called_once()
        self.assertEqual(refs, cached)
        self.assertEqual(usage['input_tokens'], 10)
        self.assertEqual(cached_usage, {})
        payload = request.call_args.args[0]
        self.assertEqual(payload['max_tool_calls'], 1)
        self.assertEqual(payload['tools'][0]['filters']['allowed_domains'], ['example.org'])
        self.assertNotIn('private-', json.dumps(payload))
        self.assertNotIn('private-', json.dumps(service.catalog(evidence.PARTITION), default=str))

    def test_unavailable_search_backs_off_and_budget_stop_is_not_swallowed(self):
        with patch.object(service, 'search_specialty', side_effect=Invalid('private-error')) as search:
            self.assertEqual(evidence.supplement(service, self.actor(), 'test-model', self.now, self.sources()), ([],{}))
            self.assertEqual(evidence.supplement(service, self.actor(), 'test-model', self.now+timedelta(minutes=1), self.sources()), ([],{}))
            search.assert_called_once()
        self.assertNotIn('private-error', json.dumps(service.catalog(evidence.PARTITION), default=str))
        with patch.object(service, 'search_specialty', side_effect=BudgetStopped('limit')):
            with self.assertRaises(BudgetStopped):
                evidence.supplement(service, self.actor(), 'test-model', self.now+timedelta(minutes=16), self.sources())

    def test_cache_write_failure_keeps_obtained_sources_and_usage_without_retry(self):
        with patch.object(service, 'request_openai', return_value=self.response()) as request, patch.object(service.services()[0], 'put_item', side_effect=OSError('full')) as write:
            refs, usage = evidence.supplement(service, self.actor(), 'test-model', self.now, self.sources())
        self.assertEqual(len(refs), 1)
        self.assertEqual(usage['output_tokens'], 20)
        request.assert_called_once()
        write.assert_called_once()
