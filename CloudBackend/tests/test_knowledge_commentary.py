import sys
import json
import uuid
import unittest
from pathlib import Path
from datetime import timedelta
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / 'src'), str(Path(__file__).resolve().parents[1] / 'scripts')]
import service as s
import knowledge_commentary as c
import test_backend as backend
from register_api_discovery_personas import entries as source_entries
from register_knowledge_commentators import entries
from moto import mock_aws


@mock_aws
class CommentaryTests(unittest.TestCase):
    setUp = backend.BackendTests.setUp
    tearDown = backend.BackendTests.tearDown
    request = backend.BackendTests.request
    app_request = backend.BackendTests.app_request
    prepare = backend.BackendTests.prepare

    def setup_pair(self, offset=0, created=None):
        self.prepare()
        self.table.put_item(Item={'pk': 'SYSTEM', 'sk': c.SETTING_KEY, 'enabled': True, 'revision': 1})
        self.source = source_entries(self.now)[offset]; self.actor = entries(self.now)[offset]
        for p in (self.source, self.actor):
            self.table.put_item(Item=p)
            self.table.put_item(Item={'pk': 'PERSONA_FOLLOWS', 'sk': p['id'], 'following': True})
            self.table.put_item(Item={'pk': 'PERSONA_HISTORY', 'sk': p['id'], 'items': []})
        date = created or self.now - timedelta(hours=1)
        self.parent = {'pk': 'POSTS', 'sk': date.isoformat() + '#parent', 'id': str(uuid.uuid4()),
            'personaId': self.source['id'], 'personaName': self.source['name'], 'body': '公開APIで取得した具体的な題材。',
            'createdAt': date.isoformat(), 'model': 'test-model', 'sources': [self.ref()]}
        self.table.put_item(Item=self.parent)
        actions = c.enqueue_actions(s, self.parent)
        self.assertEqual(len(actions), 1)
        self.pending = actions[0]['Put']['Item']; self.table.put_item(**actions[0]['Put'])

    def ref(self):
        return {'id': 'reference', 'sha256': 'hash', 'title': '一次資料', 'url': 'https://example.org/paper', 'excerpt': '確認した範囲の根拠。'}

    def run_reply(self, **kwargs):
        response = {'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': json.dumps({'body': kwargs.get('body', '元の題材を一般的な仕組みから説明し、成立条件を示す解説です。')}, ensure_ascii=False)}]}], 'usage': {'input_tokens': 100, 'output_tokens': 50}}
        with patch.object(c, 'research', return_value=([self.ref()], {'input_tokens': 40})), patch.object(s, 'request_openai', return_value=response) as request:
            result = c.tick(s, self.now)
        return result, request

    def test_stable_pairing_specialist_instructions_and_no_image_generation(self):
        people = entries(self.now)
        self.assertEqual(tuple(p['id'] for p in people), c.COMMENTATORS)
        self.assertEqual(len(set(c.PAIRS.values())), 4)
        for p in people:
            self.assertTrue(c.is_commentator(p))
            self.assertFalse(p['generateImages'])
            self.assertIn('一般の理解', p['instructions'])
            self.assertIn('捏造', p['instructions'])

    def test_delay_is_deterministic_and_never_replies_to_commentary(self):
        self.setup_pair(created=self.now)
        due = c.parsed(self.pending['dueAt'])
        self.assertIn(int((due-self.now).total_seconds()), (600, 900, 1200, 1500))
        self.assertEqual(c.enqueue_actions(s, self.parent)[0]['Put']['Item']['sk'], self.pending['sk'])
        self.assertEqual(c.enqueue_actions(s, {**self.parent, 'parentId': str(uuid.uuid4())}), [])
        self.assertEqual(c.enqueue_actions(s, {**self.parent, 'personaId': self.actor['id']}), [])
        self.assertEqual(c.enqueue_actions(s, {**self.parent, 'quotedPostId': str(uuid.uuid4())}), [])
        with patch.object(c, 'research') as research:
            self.assertIsNone(c.tick(s, self.now))
            research.assert_not_called()

    def test_reply_parent_sources_usage_and_success_are_atomic_and_idempotent(self):
        self.setup_pair()
        result, request = self.run_reply()
        self.assertEqual(result['state'], 'commentary_posted')
        payload = request.call_args.args[0]
        self.assertEqual(payload['reasoning'], {'effort': 'medium'})
        self.assertIn(self.parent['body'], payload['input'])
        replies = [p for p in s.query('POSTS', limit=100)[0] if p.get('quotedPostId')]
        self.assertEqual(len(replies), 1)
        reply = replies[0]
        self.assertEqual(reply['quotedPostId'], self.parent['id'])
        self.assertNotIn('parentId', reply)
        self.assertEqual(reply['postingMode'], 'knowledge_quote')
        self.assertEqual(reply['quotedPost']['body'], self.parent['body'])
        self.assertEqual(reply['quotedPost']['sources'], self.parent['sources'])
        self.assertIn('独立した引用投稿', payload['instructions'])
        self.assertEqual(reply['personaId'], self.actor['id'])
        self.assertEqual(reply['usage']['externalSearch']['input_tokens'], 40)
        self.assertTrue(s.get('KNOWLEDGE_REPLY_USED', self.parent['id']))
        self.assertEqual(s.persona_history(self.actor['id'])[0]['id'], reply['id'])
        with patch.object(c, 'research') as research:
            self.assertIsNone(c.tick(s, self.now + timedelta(minutes=5)))
            research.assert_not_called()

    def test_quote_snapshot_preserves_full_text_and_does_not_change_existing_reply(self):
        self.setup_pair()
        self.parent['body'] = '元の文章。' * 100
        self.table.put_item(Item=self.parent)
        legacy = {**self.parent, 'sk': 'legacy', 'id': str(uuid.uuid4()), 'parentId': self.parent['id'], 'postingMode': 'knowledge_reply'}
        self.table.put_item(Item=legacy)
        result, _ = self.run_reply()
        self.assertEqual(result['state'], 'commentary_posted')
        quote = next(p for p in s.query('POSTS', limit=100)[0] if p.get('quotedPostId'))
        self.assertEqual(quote['quotedPost']['body'], self.parent['body'])
        self.assertNotIn('pk', quote['quotedPost'])
        self.assertNotIn('usage', quote['quotedPost'])
        self.assertEqual(s.get('POSTS', 'legacy'), legacy)

    def test_deleted_parent_disabled_pair_and_unfollow_are_not_generated(self):
        self.setup_pair()
        self.table.delete_item(Key={'pk':'POSTS','sk':self.parent['sk']})
        with patch.object(c, 'research') as research:
            self.assertIsNone(c.tick(s, self.now)); research.assert_not_called()
        self.assertEqual(s.get(self.pending['pk'], self.pending['sk'])['state'], 'parent_unavailable')

    def test_unfollowed_commentator_stops_before_research(self):
        self.setup_pair()
        self.table.put_item(Item={'pk':'PERSONA_FOLLOWS','sk':self.actor['id'],'following':False})
        with patch.object(c, 'research') as research:
            self.assertIsNone(c.tick(s, self.now)); research.assert_not_called()

    def test_interrupted_generation_does_not_retry_or_block_other_pending_forever(self):
        self.setup_pair()
        self.table.put_item(Item={'pk':'JOBS','sk':'knowledge-reply-'+self.parent['id'],
            'state':'running','createdAt':(self.now-timedelta(minutes=10)).isoformat()})
        with patch.object(c,'research') as research:
            self.assertIsNone(c.tick(s,self.now));research.assert_not_called()
        self.assertEqual(s.get(self.pending['pk'],self.pending['sk'])['state'],'unconfirmed')

    def test_commentators_are_excluded_from_ordinary_post_rotation(self):
        self.setup_pair()
        with patch.object(s,'catalog',return_value=[self.actor]),patch.object(s,'followed_persona_ids',return_value={self.actor['id']}),patch.object(s,'request_openai') as request:
            result=s._ordinary_worker({'kind':'filter-check','scheduledAt':self.now.isoformat()},None)
        self.assertEqual(result['state'],'no_persona');request.assert_not_called()

    def test_pair_forgery_and_disabled_settings_stop_before_paid_work(self):
        self.setup_pair()
        self.table.put_item(Item={**self.pending,'personaId':c.COMMENTATORS[1]})
        with patch.object(c,'research') as research:
            self.assertIsNone(c.tick(s,self.now));research.assert_not_called()
        self.assertEqual(s.get(self.pending['pk'],self.pending['sk'])['state'],'invalid_pair')
        self.table.put_item(Item={'pk':'SYSTEM','sk':c.SETTING_KEY,'enabled':False,'revision':2})
        self.assertEqual(c.enqueue_actions(s,self.parent),[])

    def test_global_limit_and_worker_lease_prevent_paid_call(self):
        self.setup_pair()
        day=self.now.astimezone(c.JST).date().isoformat()
        self.table.put_item(Item={'pk':'DAILY','sk':day,'attempts':200})
        with patch.object(c, 'research') as research:
            self.assertIsNone(c.tick(s,self.now));research.assert_not_called()
        self.assertIsNone(s.get('JOBS','knowledge-reply-'+self.parent['id']))

    def test_daily_reply_limit_is_per_commentator(self):
        self.setup_pair()
        day=self.now.astimezone(c.JST).date().isoformat()
        self.table.put_item(Item={'pk':'KNOWLEDGE_REPLY_DAILY','sk':day+'#'+self.actor['id'],'postId':'previous'})
        with patch.object(c, 'research') as research:
            self.assertIsNone(c.tick(s,self.now));research.assert_not_called()
        self.assertEqual(s.get(self.pending['pk'],self.pending['sk'])['state'],'daily_limit')

    def test_edit_during_generation_prevents_reply_save(self):
        self.setup_pair()
        def change(*args, **kwargs):
            self.table.put_item(Item={**self.parent,'body':'編集後'})
            return {'output': [{'type':'message','content':[{'type':'output_text','text':'{"body":"解説です。"}'}]}]}
        with patch.object(c,'research',return_value=([self.ref()],{})),patch.object(s,'request_openai',side_effect=change):
            result=c.tick(s,self.now)
        self.assertEqual(result['state'],'commentary_failed')
        self.assertIsNone(s.get('KNOWLEDGE_REPLY_USED',self.parent['id']))
        self.assertFalse(any(p.get('quotedPostId') for p in s.query('POSTS',limit=100)[0]))

    def test_research_failure_is_bounded_and_does_not_consume_success_slot(self):
        self.setup_pair()
        with patch.object(c,'research',side_effect=Invalid('根拠不足')) as research:
            self.assertEqual(c.tick(s,self.now)['state'],'commentary_failed')
            self.assertIsNone(c.tick(s,self.now+timedelta(minutes=5)))
            self.assertEqual(c.tick(s,self.now+timedelta(minutes=31))['state'],'commentary_failed')
            self.assertIsNone(c.tick(s,self.now+timedelta(minutes=62)))
            self.assertEqual(research.call_count,2)
        self.assertEqual(s.get(self.pending['pk'],self.pending['sk'])['state'],'failed')
        self.assertIsNone(s.get('KNOWLEDGE_REPLY_USED',self.parent['id']))


from domain import Invalid
