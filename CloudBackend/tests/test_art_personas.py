import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import boto3
from moto import mock_aws
import test_backend as fixture
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from register_art_personas import entries, register, TOKYO_DOMAINS, COLLECTION_DOMAINS, ICON_NAMES
from domain import MAX_PERSONAS, source_settings
import register_youtube_personas

@mock_aws
class ArtPersonaTests(unittest.TestCase):
    setUp=fixture.BackendTests.setUp
    tearDown=fixture.BackendTests.tearDown

    def test_three_distinct_roles_reliable_sources_and_archive(self):
        people=entries(self.now)
        self.assertEqual(len(people),3)
        self.assertEqual(len({p['id'] for p in people}),3)
        self.assertEqual([p['id'] for p in people],[p['id'] for p in entries()])
        for item in people:
            self.assertLessEqual(len(item['displayTitle']),10)
            self.assertLessEqual(len(item['introduction']),18)
            self.assertFalse(item['generateImages'])
            self.assertEqual(item['publicFeedSourceIds'],[])
            self.assertEqual(item['documentIds'],[])
            self.assertEqual(item['externalSearchMode'],'web')
            self.assertTrue(item['externalSearchEnabled'])
            self.assertTrue(json.loads(item['archive'])['configuration']['liveInformationSearch'])
            self.assertEqual(source_settings({},item)['externalSearchDomains'],sorted(item['externalSearchDomains']))
            for phrase in ['所蔵と展示中を区別','開催中・開催予定・終了済み','同名展の過去年','鑑賞・訪問経験','AI画像を実物として','確認できなければ未確認']:
                self.assertIn(phrase,item['instructions'])
        self.assertEqual(set(people[0]['externalSearchDomains']),set(TOKYO_DOMAINS))
        self.assertEqual(set(people[1]['externalSearchDomains']),set(COLLECTION_DOMAINS))
        self.assertIn('どこを見ると面白いか',people[1]['instructions'])
        self.assertIn('どこにも展覧会がない',people[2]['instructions'])
        self.assertIn('出品リスト',people[2]['instructions'])
        self.assertIn('文豪の文学展ではなく',people[2]['instructions'])

    def test_65_to_68_is_atomic_and_repeat_preserves_existing_edits(self):
        self.table.put_item(Item={'pk':'SYSTEM','sk':'PERSONA_COUNT','personaCount':65})
        people=entries(self.now);client=boto3.client('dynamodb')
        self.assertEqual(register(self.table,client,people,'test-table'),3)
        p=people[0];self.table.update_item(Key={'pk':'PERSONAS','sk':p['id']},UpdateExpression='SET introduction=:v',ExpressionAttributeValues={':v':'本人の編集'})
        self.table.put_item(Item={'pk':'PERSONA_FOLLOWS','sk':p['id'],'following':False})
        self.assertEqual(register(self.table,client,people,'test-table'),0)
        self.assertEqual(self.table.get_item(Key={'pk':'PERSONAS','sk':p['id']})['Item']['introduction'],'本人の編集')
        self.assertFalse(self.table.get_item(Key={'pk':'PERSONA_FOLLOWS','sk':p['id']})['Item']['following'])
        self.assertEqual(int(self.table.get_item(Key={'pk':'SYSTEM','sk':'PERSONA_COUNT'})['Item']['personaCount']),68)

    def test_capacity_and_follow_conflict_leave_no_partial_registration(self):
        people=entries(self.now);client=boto3.client('dynamodb')
        self.table.put_item(Item={'pk':'SYSTEM','sk':'PERSONA_COUNT','personaCount':MAX_PERSONAS-2})
        with self.assertRaises(ValueError):register(self.table,client,people,'test-table')
        self.table.put_item(Item={'pk':'SYSTEM','sk':'PERSONA_COUNT','personaCount':65})
        self.table.put_item(Item={'pk':'PERSONA_FOLLOWS','sk':people[1]['id'],'following':False})
        with self.assertRaises(Exception):register(self.table,client,people,'test-table')
        for p in people:self.assertNotIn('Item',self.table.get_item(Key={'pk':'PERSONAS','sk':p['id']}))
        self.assertEqual(int(self.table.get_item(Key={'pk':'SYSTEM','sk':'PERSONA_COUNT'})['Item']['personaCount']),65)

    def test_shared_icon_registration_rejects_mismatched_factory_before_aws(self):
        args=['registration','--profile','p','--account','a','--table','t','--bucket','b','--icons','.']
        with patch.object(sys,'argv',args),patch('subprocess.check_output') as credentials:
            with self.assertRaises(ValueError):register_youtube_personas.main(entries,ICON_NAMES[:2])
            credentials.assert_not_called()
