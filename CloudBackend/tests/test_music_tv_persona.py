import json
import sys
import unittest
from pathlib import Path
from moto import mock_aws
import boto3
import test_backend as fixture
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from register_music_tv_persona import entry,register

@mock_aws
class MusicTVPersonaTests(unittest.TestCase):
    setUp=fixture.BackendTests.setUp
    tearDown=fixture.BackendTests.tearDown

    def test_last_slot_registration_is_atomic_and_repeat_keeps_existing(self):
        self.table.put_item(Item={'pk':'SYSTEM','sk':'PERSONA_COUNT','personaCount':63})
        item=entry(self.now)
        self.assertTrue(register(self.table,boto3.client('dynamodb'),item,'test-table'))
        self.assertEqual(self.table.get_item(Key={'pk':'SYSTEM','sk':'PERSONA_COUNT'})['Item']['personaCount'],64)
        self.assertTrue(self.table.get_item(Key={'pk':'PERSONA_FOLLOWS','sk':item['id']})['Item']['following'])
        self.assertFalse(register(self.table,boto3.client('dynamodb'),{**item,'instructions':'上書きしない'},'test-table'))
        saved=self.table.get_item(Key={'pk':'PERSONAS','sk':item['id']})['Item']
        self.assertEqual(saved['instructions'],item['instructions'])
        self.assertTrue(json.loads(saved['archive'])['configuration']['liveInformationSearch'])
        self.assertEqual(saved['publicFeedSourceIds'],[])

    def test_full_catalog_stops_before_creating_persona(self):
        self.table.put_item(Item={'pk':'SYSTEM','sk':'PERSONA_COUNT','personaCount':64})
        item=entry(self.now)
        with self.assertRaises(ValueError):register(self.table,boto3.client('dynamodb'),item,'test-table')
        self.assertNotIn('Item',self.table.get_item(Key={'pk':'PERSONAS','sk':item['id']}))

    def test_follow_conflict_rolls_back_persona_and_count(self):
        self.table.put_item(Item={'pk':'SYSTEM','sk':'PERSONA_COUNT','personaCount':63})
        item=entry(self.now)
        self.table.put_item(Item={'pk':'PERSONA_FOLLOWS','sk':item['id'],'following':False})
        with self.assertRaises(Exception):register(self.table,boto3.client('dynamodb'),item,'test-table')
        self.assertEqual(self.table.get_item(Key={'pk':'SYSTEM','sk':'PERSONA_COUNT'})['Item']['personaCount'],63)
        self.assertNotIn('Item',self.table.get_item(Key={'pk':'PERSONAS','sk':item['id']}))
