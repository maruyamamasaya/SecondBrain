import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, Mock
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / 'src'), str(Path(__file__).resolve().parents[1] / 'scripts')]
import open_data as o
import public_feeds as f
import news_images
import knowledge_discovery
import persona_monitoring
from register_open_data_personas import entries
NOW = datetime(2026,11,24,tzinfo=timezone.utc)


def source(key): return next(s for s in f.SOURCES if s['id']=='open-data-'+key)


class OpenDataTests(unittest.TestCase):
    def test_loc_uses_official_small_sample_and_rotates_without_inventing_newness(self):
        from datetime import timedelta
        self.assertEqual(o.request_source(source('loc'), NOW)['url'], 'https://loc-sanborn-maps.s3.amazonaws.com/sample-data/metadata.json')
        data = [{'Id':f'http://www.loc.gov/item/{i}/', 'Title':f'Map {i}', 'Date':'1918', 'Location_text':['Town'], 'Notes':['2 sheets']} for i in range(24)]
        first = o.parse(json.dumps(data).encode(), source('loc'), NOW)
        second = o.parse(json.dumps(data).encode(), source('loc'), NOW + timedelta(hours=6))
        self.assertEqual(len(first), 8)
        self.assertFalse({r['url'] for r in first} & {r['url'] for r in second})
        self.assertTrue(all(r['url'].startswith('https://www.loc.gov/item/') for r in first))
        self.assertIn('新着ではない', first[0]['excerpt'])
        self.assertIn('1918', first[0]['excerpt'])
        self.assertEqual(o.parse(json.dumps([{'Id':'http://evil.test/item/1','Title':'Bad'}]).encode(),source('loc'),NOW), [])
        with self.assertRaises(ValueError):o.parse(b'{"error":"invalid"}',source('loc'),NOW)

    def test_people_sources_are_isolated_and_estat_is_paused(self):
        people=entries(NOW)
        self.assertEqual(len(people),10)
        self.assertEqual(len({p['id'] for p in people}),10)
        for person, definition in zip(people,o.DEFINITIONS):
            key=definition[0]
            self.assertEqual(person['id'],o.ACTOR_IDS[key])
            self.assertEqual(person['publicFeedSourceIds'],[source(key)['id']])
            self.assertEqual(source(key)['personaIds'],[person['id']])
            self.assertFalse(person['externalSearchEnabled'])
            self.assertFalse(person['generateImages'])
            self.assertEqual(person['enabled'],key!='estat')
            self.assertTrue(knowledge_discovery.is_actor(person))
            self.assertIn(person['id'],persona_monitoring.DAILY_PERSONAS)
            self.assertLessEqual(len(person['instructions']),6000)
        with self.assertRaises(ValueError):o.request_source(source('estat'),NOW)
        for key in o.ACTOR_IDS.keys()-{'estat'}:
            self.assertTrue(o.request_source(source(key),NOW)['url'].startswith('https://'))

    def test_art_keeps_full_description_image_and_source_link(self):
        chicago={'id':1,'title':'Painting','description':'深い解説'*300,'image_id':'abc-123','is_public_domain':True,'artist_display':'Artist'}
        rows=o.parse(json.dumps({'data':[chicago]}).encode(),source('chicago'),NOW)
        self.assertEqual(len(rows),1);self.assertGreater(len(rows[0]['excerpt']),500)
        self.assertEqual(rows[0]['imageSourceURL'],rows[0]['url'])
        self.assertIn('CC0',rows[0]['imageLicense'])
        self.assertTrue(rows[0]['imageURL'].endswith('default.jpg'))
        private=o.parse(json.dumps({'data':[{**chicago,'is_public_domain':False}]}).encode(),source('chicago'),NOW)
        self.assertNotIn('imageURL',private[0])
        self.assertEqual(o.parse(json.dumps({'data':[{**chicago,'description':'','short_description':''}]}).encode(),source('chicago'),NOW),[])
        cleveland={'title':'Craft','description':'解説','url':'https://www.clevelandart.org/art/1','share_license_status':'CC0','images':{'web':{'url':'https://openaccess-cdn.clevelandart.org/a.jpg'}}}
        self.assertIn('imageURL',o.parse(json.dumps({'data':[cleveland]}).encode(),source('cleveland'),NOW)[0])
        cleveland['images']['web']['url']='https://evil.test/a.jpg'
        self.assertNotIn('imageURL',o.parse(json.dumps({'data':[cleveland]}).encode(),source('cleveland'),NOW)[0])

    def test_all_non_art_parsers_and_safe_links(self):
        fixtures={
          'europepmc': {'resultList':{'result':[{'id':'123','source':'MED','title':'Memory','abstractText':'Results and methods'}]}},
          'nasa':{'collection':{'items':[{'data':[{'nasa_id':'a1','title':'Nebula','description':'Gas clouds','secondary_creator':'NASA/JPL'}],'links':[{'href':'https://images-assets.nasa.gov/image/a/a.jpg','render':'image','rel':'preview'}]}]}},
          'loc':[{'Title':'Map','Id':'http://www.loc.gov/item/1/','Notes':['Historic map'],'Date':'1918','Location_text':['Olivet']}],
          'worldbank':[{},[{'indicator':{'id':'SP.POP.TOTL','value':'Population'},'country':{'value':'Japan'},'date':'2024','value':123}]],
          'gbif':{'results':[{'key':1,'scientificName':'Passer montanus','country':'Japan','decimalLatitude':1,'recordedBy':'private-name'}]},
          'nobel':{'nobelPrizes':[{'awardYear':'2025','category':{'en':'Physics'},'laureates':[{'knownName':{'en':'Name'},'motivation':{'en':'Discovery'}}]}]},
        }
        for key,payload in fixtures.items():
            with self.subTest(key=key):
                rows=o.parse(json.dumps(payload).encode(),source(key),NOW)
                self.assertEqual(len(rows),1)
                self.assertEqual(rows[0]['publishedAt'],NOW.isoformat())
                self.assertLessEqual(len(rows[0]['excerpt']),1800)
                self.assertNotIn('private-name',rows[0]['excerpt'])
        atom=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/1234.5678v1</id><title>Paper</title><summary>Abstract</summary></entry></feed>'
        self.assertEqual(len(o.parse(atom,source('arxiv'),NOW)),1)
        with self.assertRaises(ValueError):o.parse(b'<!DOCTYPE feed><feed/>',source('arxiv'),NOW)

    def test_reference_retains_image_provenance_and_longer_excerpt(self):
        item=o.parse(json.dumps({'data':[{'id':1,'title':'Painting','description':'美術'*600,'image_id':'abc','is_public_domain':True}]}).encode(),source('chicago'),NOW)[0]
        view={'enabled':True,'sources':[{**source('chicago'),'state':'ok','stale':False,'checkedAt':NOW.isoformat(),'items':[item]}]}
        table=Mock();table.get_item.return_value={}
        with patch.object(f,'snapshot',return_value=view):
            refs=f.references(table,entries(NOW)[0],NOW)
        self.assertEqual(len(refs),1);self.assertGreater(len(refs[0]['excerpt']),500)
        self.assertLessEqual(len(refs[0]['excerpt']),1900)
        self.assertEqual(refs[0]['imageSourceURL'],refs[0]['url'])
        self.assertIsNotNone(o.image_candidate(refs[0]))
        self.assertIsNone(o.image_candidate({**refs[0],'imageSourceURL':'https://evil.test'}))
        request=Mock(return_value={'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'{"selected":[0],"secondReason":""}'}]}]})
        reader=Mock(side_effect=AssertionError('公式API画像を再スクレイプしない'))
        result=news_images.enrich(refs,actor=entries(NOW)[0],body='Painting',model='mock',request=request,reader=reader)
        self.assertEqual(result[0]['imageURL'],refs[0]['imageURL']);reader.assert_not_called()

    def test_cache_reads_more_than_fifty_sources_and_pause_is_not_failure(self):
        table=Mock();table.query.side_effect=[{'Items':[{'sk':'a'}],'LastEvaluatedKey':{'pk':'PUBLIC_FEEDS','sk':'a'}},{'Items':[{'sk':'b'}]}]
        self.assertEqual(set(f.records(table)),{'a','b'})
        self.assertIn('ExclusiveStartKey',table.query.call_args.kwargs)
        with patch.object(f,'SOURCES',[source('estat')]),patch.object(f,'settings',return_value={'enabled':True}),patch.object(f,'records',return_value={}):
            reader=Mock();self.assertEqual(f.refresh(table,NOW,reader=reader)['failed'],0);reader.assert_not_called()
            self.assertEqual(f.snapshot(table,NOW)['sources'][0]['state'],'waitingKey')

    def test_atomic_registration_is_idempotent_and_preserves_existing(self):
        import boto3
        from moto import mock_aws
        from register_coffee_ai_personas import register
        with mock_aws():
            resource=boto3.resource('dynamodb',region_name='ap-northeast-1')
            table=resource.create_table(TableName='test',KeySchema=[{'AttributeName':'pk','KeyType':'HASH'},{'AttributeName':'sk','KeyType':'RANGE'}],AttributeDefinitions=[{'AttributeName':'pk','AttributeType':'S'},{'AttributeName':'sk','AttributeType':'S'}],BillingMode='PAY_PER_REQUEST')
            table.put_item(Item={'pk':'SYSTEM','sk':'PERSONA_COUNT','personaCount':37})
            table.put_item(Item={'pk':'PERSONAS','sk':'old','name':'保持'})
            client=boto3.client('dynamodb',region_name='ap-northeast-1')
            self.assertEqual(register(table,client,entries(NOW),'test'),10)
            self.assertEqual(register(table,client,entries(NOW),'test'),0)
            self.assertEqual(table.get_item(Key={'pk':'SYSTEM','sk':'PERSONA_COUNT'})['Item']['personaCount'],47)
            self.assertEqual(table.get_item(Key={'pk':'PERSONAS','sk':'old'})['Item']['name'],'保持')
