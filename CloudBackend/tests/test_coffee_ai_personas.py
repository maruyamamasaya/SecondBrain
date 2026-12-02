import json
import sys
import unittest
from pathlib import Path
import boto3
from moto import mock_aws
import test_backend as fixture
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from register_coffee_ai_personas import entries, register
from domain import MAX_PERSONAS
import public_feeds

@mock_aws
class CoffeeAIPersonaTests(unittest.TestCase):
    setUp = fixture.BackendTests.setUp
    tearDown = fixture.BackendTests.tearDown

    def test_add_six_at_fifty_and_keep_edits_on_repeat(self):
        self.table.put_item(Item=dict(pk='SYSTEM', sk='PERSONA_COUNT', personaCount=50))
        items = entries(self.now)
        client = boto3.client('dynamodb')
        self.assertEqual(register(self.table, client, items, 'test-table'), 6)
        self.assertEqual(self.table.get_item(Key=dict(pk='SYSTEM', sk='PERSONA_COUNT'))['Item']['personaCount'], 56)
        item = {**items[0], 'instructions': '編集済み'}
        self.table.put_item(Item=item)
        self.assertEqual(register(self.table, client, items, 'test-table'), 0)
        self.assertEqual(self.table.get_item(Key=dict(pk='PERSONAS', sk=item['id']))['Item']['instructions'], '編集済み')
        sources = {s['id'] for s in public_feeds.SOURCES}
        for item in items:
            self.assertTrue(item['externalSearchEnabled'])
            self.assertTrue(item['externalSearchDomains'])
            self.assertTrue(set(item['publicFeedSourceIds']) <= sources)
            self.assertIn('日本語', item['instructions'])
            self.assertTrue(json.loads(item['archive'])['configuration']['liveInformationSearch'])
            self.assertTrue(self.table.get_item(Key=dict(pk='PERSONA_FOLLOWS', sk=item['id']))['Item']['following'])

    def test_practice_persona_is_stable_and_does_not_claim_real_experiments(self):
        first = next(i for i in entries(self.now) if 'AI活用ラボ' in i['name'])
        second = next(i for i in entries() if 'AI活用ラボ' in i['name'])
        self.assertEqual(first['id'], second['id'])
        self.assertEqual(first['displayTitle'], 'AI活用の実験係')
        for phrase in ('試し方の提案', '短い入力例', '対象プラン', '検証済みを装わない'):
            self.assertIn(phrase, first['instructions'])
        self.assertFalse(first['generateImages'])
        self.assertTrue(first['externalSearchEnabled'])
        self.assertTrue(json.loads(first['archive'])['configuration']['liveInformationSearch'])

    def test_limit_and_follow_conflict_leave_no_partial_registration(self):
        client = boto3.client('dynamodb')
        items = entries(self.now)
        self.table.put_item(Item=dict(pk='SYSTEM', sk='PERSONA_COUNT', personaCount=MAX_PERSONAS-4))
        with self.assertRaises(ValueError): register(self.table, client, items, 'test-table')
        self.assertFalse(any(i['pk'] == 'PERSONAS' for i in self.table.scan()['Items']))
        self.table.put_item(Item=dict(pk='SYSTEM', sk='PERSONA_COUNT', personaCount=50))
        self.table.put_item(Item=dict(pk='PERSONA_FOLLOWS', sk=items[-1]['id'], following=False))
        with self.assertRaises(Exception): register(self.table, client, items, 'test-table')
        self.assertFalse(any(i['pk'] == 'PERSONAS' for i in self.table.scan()['Items']))
        self.assertEqual(self.table.get_item(Key=dict(pk='SYSTEM', sk='PERSONA_COUNT'))['Item']['personaCount'], 50)
