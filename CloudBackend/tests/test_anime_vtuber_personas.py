import json
import sys
import unittest
from pathlib import Path
import boto3
from moto import mock_aws
import test_backend as fixture
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from register_anime_vtuber_personas import entries, register
from domain import MAX_PERSONAS, source_settings

@mock_aws
class AnimeVTuberPersonaTests(unittest.TestCase):
    setUp=fixture.BackendTests.setUp
    tearDown=fixture.BackendTests.tearDown

    def test_four_official_roles_and_broad_search_configuration(self):
        items=entries(self.now)
        self.assertEqual(len(items),4)
        self.assertEqual(len({i['id'] for i in items}),4)
        self.assertEqual([i['id'] for i in items],[i['id'] for i in entries()])
        for item in items:
            self.assertLessEqual(len(item['displayTitle']),10)
            self.assertLessEqual(len(item['introduction']),18)
            self.assertLessEqual(len(item['externalSearchTopics']),500)
            self.assertEqual(source_settings({},item)['externalSearchDomains'],[])
            self.assertEqual(item['publicFeedSourceIds'],[])
            self.assertFalse(item['generateImages'])
            self.assertTrue(item['externalSearchEnabled'])
            self.assertTrue(json.loads(item['archive'])['configuration']['liveInformationSearch'])
            for phrase in ('一次情報に限定', '個人勢', '日本語', '公式情報へ遡れなければ見送る', '視聴・来場・購入経験を捏造せず'):
                self.assertIn(phrase,item['instructions'])
            self.assertIn('まとめ・切り抜き・噂を除外',item['externalSearchTopics'])
        self.assertIn('ネタバレあり',items[1]['instructions'])
        self.assertIn('歌詞の転載や翻訳',items[3]['instructions'])

    def test_56_to_60_is_atomic_repeat_preserves_edits_and_existing_follow(self):
        self.table.put_item(Item=dict(pk='SYSTEM',sk='PERSONA_COUNT',personaCount=56))
        old=dict(pk='PERSONAS',sk='existing',name='既存',instructions='保持')
        self.table.put_item(Item=old)
        items=entries(self.now);client=boto3.client('dynamodb')
        self.assertEqual(register(self.table,client,items,'test-table'),4)
        self.assertEqual(self.table.get_item(Key=dict(pk='SYSTEM',sk='PERSONA_COUNT'))['Item']['personaCount'],60)
        self.table.put_item(Item={**items[0],'instructions':'編集済み'})
        self.table.put_item(Item=dict(pk='PERSONA_FOLLOWS',sk=items[0]['id'],following=False))
        self.assertEqual(register(self.table,client,items,'test-table'),0)
        self.assertEqual(self.table.get_item(Key=dict(pk='PERSONAS',sk=items[0]['id']))['Item']['instructions'],'編集済み')
        self.assertFalse(self.table.get_item(Key=dict(pk='PERSONA_FOLLOWS',sk=items[0]['id']))['Item']['following'])
        self.assertEqual(self.table.get_item(Key=dict(pk='PERSONAS',sk='existing'))['Item'],old)

    def test_limit_and_follow_collision_rollback_all_four(self):
        items=entries(self.now);client=boto3.client('dynamodb')
        self.table.put_item(Item=dict(pk='SYSTEM',sk='PERSONA_COUNT',personaCount=MAX_PERSONAS-3))
        with self.assertRaises(ValueError):register(self.table,client,items,'test-table')
        self.table.put_item(Item=dict(pk='SYSTEM',sk='PERSONA_COUNT',personaCount=56))
        self.table.put_item(Item=dict(pk='PERSONA_FOLLOWS',sk=items[-1]['id'],following=False))
        with self.assertRaises(Exception):register(self.table,client,items,'test-table')
        for item in items:self.assertNotIn('Item',self.table.get_item(Key=dict(pk='PERSONAS',sk=item['id'])))
        self.assertEqual(self.table.get_item(Key=dict(pk='SYSTEM',sk='PERSONA_COUNT'))['Item']['personaCount'],56)
