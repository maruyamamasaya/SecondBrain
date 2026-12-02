import unittest
from datetime import datetime, timezone
import test_public_feeds as fixtures
import public_feeds as f

class RegionalTests(unittest.TestCase):
 def test_filter_before_limit_and_author_and_volcano_titles(self):
  nodes=[]
  for i in range(20):
   region='東京地方' if i<15 else '鹿児島地方気象台'
   nodes.append(f'<entry><title>降灰予報</title><author><name>{region}</name></author><link href="https://example.com/{i}"/><updated>{fixtures.NOW.isoformat()}</updated></entry>')
  source={**fixtures.SOURCE,'regionTerms':['鹿児島'],'titleTerms':['降灰']}
  result=f.parse(('<feed>'+''.join(nodes)+'</feed>').encode(),source,fixtures.NOW)
  self.assertEqual(len(result),5)
  self.assertEqual(f.parse(('<feed>'+''.join(nodes)+'</feed>').encode(),{**source,'titleTerms':['地震']},fixtures.NOW),[])

 def test_personas_have_separate_sources_and_official_search(self):
  import sys
  from pathlib import Path
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
  from register_regional_personas import entries
  people=entries(fixtures.NOW)
  self.assertEqual(len(people),2)
  self.assertFalse(set(people[0]['publicFeedSourceIds']) & set(people[1]['publicFeedSourceIds']))
  for p in people:
   self.assertTrue(p['externalSearchEnabled']);self.assertFalse(p['generateImages'])
   import json
   configured=json.loads((Path(__file__).resolve().parents[1]/'src/public_feed_sources.json').read_text())
   self.assertTrue(set(p['publicFeedSourceIds']) <= {s['id'] for s in configured})

from moto import mock_aws
from unittest.mock import patch
@mock_aws
class SharedFetchTests(fixtures.CacheTests):
 def test_same_url_and_validators_share_default_http(self):
  sources=[{**fixtures.SOURCE,'id':str(i)} for i in range(3)]
  with patch.object(f,'SOURCES',sources), patch.object(f,'fetch',return_value=(fixtures.xml(),{})) as reader:
   result=f.refresh(self.table,fixtures.NOW)
   self.assertEqual(result['checked'],3)
   self.assertEqual(reader.call_count,1)

@mock_aws
class RegistrationTests(unittest.TestCase):
 def test_sixty_to_sixty_two_atomic_and_repeat_preserves_follow(self):
  import sys,boto3
  from pathlib import Path
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
  from register_regional_personas import entries
  from register_coffee_ai_personas import register
  table=boto3.resource('dynamodb',region_name='ap-northeast-1').create_table(TableName='regional',KeySchema=[{'AttributeName':'pk','KeyType':'HASH'},{'AttributeName':'sk','KeyType':'RANGE'}],AttributeDefinitions=[{'AttributeName':'pk','AttributeType':'S'},{'AttributeName':'sk','AttributeType':'S'}],BillingMode='PAY_PER_REQUEST')
  table.put_item(Item={'pk':'SYSTEM','sk':'PERSONA_COUNT','personaCount':60})
  people=entries(fixtures.NOW);client=boto3.client('dynamodb',region_name='ap-northeast-1')
  self.assertEqual(register(table,client,people,'regional'),2)
  self.assertEqual(table.get_item(Key={'pk':'SYSTEM','sk':'PERSONA_COUNT'})['Item']['personaCount'],62)
  table.put_item(Item={'pk':'PERSONA_FOLLOWS','sk':people[0]['id'],'following':False})
  self.assertEqual(register(table,client,entries(fixtures.NOW),'regional'),0)
  self.assertFalse(table.get_item(Key={'pk':'PERSONA_FOLLOWS','sk':people[0]['id']})['Item']['following'])
