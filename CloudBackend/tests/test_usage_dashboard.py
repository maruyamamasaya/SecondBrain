import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from moto import mock_aws
import test_backend as fixture
import service
import usage_dashboard as usage
import token_pricing


@mock_aws
class UsageTests(unittest.TestCase):
    setUp = fixture.BackendTests.setUp
    tearDown = fixture.BackendTests.tearDown
    request = fixture.BackendTests.request
    app_request = fixture.BackendTests.app_request

    def record(self, pk, identity, at, **values):
        self.table.put_item(Item={'pk': pk, 'sk': at+'#'+identity, 'personaId': identity, 'personaName': identity, 'createdAt': at, **values})

    def test_jst_month_boundary_missing_search_deleted_and_zero_people(self):
        self.table.put_item(Item={'pk':'PERSONAS', 'sk':'zero', 'id':'zero', 'name':'未生成'})
        self.record('POSTS', 'a', '2026-10-31T15:00:00.000000+00:00', usage={'input_tokens':100,'output_tokens':20,'total_tokens':120,'externalSearch':{'input_tokens':8,'output_tokens':2}}, images=[{'index':0},{'index':1}])
        self.record('POSTS', 'a', '2026-10-31T14:59:59.000000+00:00', usage={'input_tokens':900,'output_tokens':900})
        self.record('POSTS', 'a', '2026-11-01T01:00:00.000000+00:00', usage={})
        self.record('ARTICLES', 'deleted', '2026-11-01T01:00:00.000000+00:00', usage={'input_tokens':50,'output_tokens':10}, headerImage={'sha256':'x'})
        self.record('POSTS', 'future', '2026-12-01T01:00:00.000000+00:00', usage={})
        result=usage.summary(service,'month',datetime(2026,11,20,tzinfo=timezone.utc))
        rows={r['personaId']:r for r in result['items']}
        a=rows['a']
        self.assertEqual((a['generations'],a['inputTokens'],a['outputTokens'],a['searchInputTokens'],a['searchOutputTokens'],a['missing'],a['images']), (2,100,20,8,2,1,2))
        self.assertEqual(rows['deleted']['articles'],1)
        self.assertEqual(rows['zero']['generations'],0)
        self.assertNotIn('future',rows)
        self.assertFalse(any(c['truncated'] for c in result['coverage']))

    def test_daily_ranges_and_invalid_period(self):
        now=datetime(2026,11,20,3,tzinfo=timezone.utc)
        self.assertTrue(usage.summary(service,'7',now)['startAt'].startswith('2026-11-13T15:'))
        self.assertTrue(usage.summary(service,'30',now)['startAt'].startswith('2026-10-21T15:'))
        with self.assertRaises(service.Invalid): usage.summary(service,'all',now)
        for value in ({}, {'input_tokens':True,'output_tokens':1}, {'input_tokens':-1,'output_tokens':1}):
            self.assertIsNone(usage.tokens(value))

    def test_bounded_pagination_and_projections(self):
        class Table:
            def __init__(self): self.calls=[]
            def query(self,**args):
                self.calls.append(args)
                return {'Items':[], 'LastEvaluatedKey':{'pk':args['ExpressionAttributeValues'][':pk'],'sk':'next'}}
        table=Table()
        with patch.object(service,'services',return_value=(table,None,None)), patch.object(service,'catalog',return_value=[]):
            result=usage.summary(service,'month')
        self.assertEqual(len(table.calls),20)
        self.assertTrue(all(c['truncated'] for c in result['coverage']))
        self.assertIn('ExclusiveStartKey',table.calls[1])
        self.assertNotIn('body',table.calls[0]['ProjectionExpression'])

    def test_admin_route_and_reject_app_scope(self):
        status,value=self.request('GET','/v1/usage')
        self.assertEqual(status,200,value)
        self.assertEqual(self.request('GET','/v1/usage',subject='other')[0],403)
        self.assertEqual(self.app_request('GET','/v1/usage')[0],403)

    def test_estimate_mixed_models_cache_missing_unknown_and_search(self):
        at='2026-11-01T01:00:00.000000+00:00'
        self.record('POSTS','a',at,model='gpt-5.6-luna',usage={'input_tokens':1000,'output_tokens':100,'input_tokens_details':{'cached_tokens':200},'externalSearch':{'input_tokens':100,'output_tokens':10}})
        self.record('ARTICLES','a',at,model='gpt-5.6-terra',usage={'input_tokens':1000,'output_tokens':100})
        self.record('POSTS','unknown',at,model='gpt-future',usage={'input_tokens':1000,'output_tokens':100})
        self.record('POSTS','missing',at,model='gpt-5.6-luna',usage={})
        value=usage.summary(service,'month',datetime(2026,11,20,tzinfo=timezone.utc))
        rows={r['personaId']:r for r in value['items']}
        e=rows['a']['estimate']
        # Luna: 800*.2+200*.02+100*1.2 = 284 microUSD; search 32; Terra 3200.
        self.assertEqual(e['nanoUsd'],3_516_000)
        self.assertEqual((e['priced'],e['unpriced'],e['cacheAssumed']),(3,1,2))
        self.assertEqual(len(e['models']),3)
        self.assertEqual(next(m for m in e['models'] if m['model']=='gpt-5.6-luna')['cachedInputTokens'],200)
        self.assertEqual(rows['unknown']['estimate']['unpriced'],1)
        self.assertEqual(rows['missing']['estimate']['unpriced'],1)
        self.assertEqual(value['pricing']['checkedAt'],'2026-11-20')
        self.assertEqual(value['pricing']['currency'],'USD')

    def test_cost_long_context_per_request_and_invalid_cache(self):
        for count,multiplier in ((272000,1),(272001,2)):
            e=token_pricing.empty()
            pair=(count,100)
            token_pricing.add(e,'gpt-5.6-luna',{'input_tokens_details':{'cached_tokens':0}},pair)
            self.assertEqual(e['nanoUsd'],count*200*multiplier+100*1200*(1 if multiplier==1 else 1.5))
        e=token_pricing.empty()
        for cached in (-1,True,1001,'20'):
            token_pricing.add(e,'gpt-5.6-luna',{'input_tokens_details':{'cached_tokens':cached}},(1000,10))
        token_pricing.add(e,'gpt-5.6-luna-unknown',{},(1000,10))
        self.assertEqual((e['nanoUsd'],e['priced'],e['unpriced']),(0,0,5))
        e=token_pricing.empty()
        token_pricing.add(e,'gpt-5.6-luna',{'input_tokens_details':{'cached_tokens':1000}},(1000,0))
        self.assertEqual(e['nanoUsd'],20000)
        self.assertEqual(e['cacheAssumed'],0)

    def test_body_images_search_breakdown_and_batch_is_not_multiplied(self):
        at='2026-11-01T01:00:00.000000+00:00'
        image_usage={'input_tokens':100, 'input_tokens_details':{'text_tokens':100,'image_tokens':0}, 'output_tokens':200,'cached_tokens':0}
        generation={'model':'gpt-image-2.6-flare','usage':image_usage,'count':3}
        self.record('POSTS','a',at,model='gpt-5.6-luna',usage={'input_tokens':1000,'output_tokens':100,'externalSearch':{'input_tokens':100,'output_tokens':10,'web_search_requests':2}}, images=[{}, {}, {}], imageGeneration=generation)
        row=usage.summary(service,'month',datetime(2026,11,20,tzinfo=timezone.utc))['items'][0]
        p=row['costBreakdown']
        self.assertEqual(p['body']['nanoUsd'],320000)
        self.assertEqual(p['images']['nanoUsd'],6500000)  # batch total, not times three
        self.assertEqual(p['search']['nanoUsd'],20032000)
        self.assertEqual(row['estimate']['nanoUsd'],26852000)
        self.assertEqual(row['estimate']['unpriced'],0)
        self.assertEqual(p['search']['toolRequests'],2)
        self.assertEqual(p['search']['toolNanoUsd'],20000000)

    def test_historical_article_media_lookup_once_and_missing_cost_stays_unknown(self):
        at='2026-11-01T01:00:00.000000+00:00'
        self.record('ARTICLES','old',at,id='old-id',headerImage={'sha256':'a'},usage={})
        image_usage={'input_tokens':10,'input_tokens_details':{'text_tokens':10,'image_tokens':0},'output_tokens':100}
        self.table.put_item(Item={'pk':'POST_MEDIA','sk':'old-id','images':[{'usage':image_usage},{'usage':image_usage}]})
        self.record('POSTS','missing',at,images=[{}],imageUsage={})
        rows={r['personaId']:r for r in usage.summary(service,'month',datetime(2026,11,20,tzinfo=timezone.utc))['items']}
        self.assertEqual(rows['old']['costBreakdown']['images']['nanoUsd'],3050000)
        self.assertEqual(rows['old']['costBreakdown']['images']['legacyAssumed'],1)
        self.assertEqual(rows['missing']['costBreakdown']['images']['unpriced'],1)

    def test_image_cached_mixed_input_and_bad_breakdowns(self):
        e=token_pricing.empty()
        u={'input_tokens':100,'input_tokens_details':{'text_tokens':80,'image_tokens':20},'output_tokens':10,'cached_tokens':15,'cached_tokens_details':{'cached_text_tokens':10,'cached_image_tokens':5}}
        token_pricing.image(e,{'model':'gpt-image-2.6-flare','usage':u})
        self.assertEqual(e['nanoUsd'],792500)
        self.assertEqual(e['models']['gpt-image-2.6-flare']['cachedInputTokens'],15)
        for bad in ({}, {**u,'cached_tokens':True}, {**u,'cached_tokens':0}, {**u,'input_tokens':99}, {**u,'output_tokens_details':{'image_tokens':9,'text_tokens':1}}):
            e=token_pricing.empty();token_pricing.image(e,{'model':'gpt-image-2.6-flare','usage':bad})
            self.assertEqual((e['nanoUsd'],e['unpriced']),(0,1))
        for count in (None,-1,True,'2'):
            e=token_pricing.empty();token_pricing.web_search(e,{'web_search_requests':count})
            self.assertEqual((e['nanoUsd'],e['unpriced']),(0,1))
        e=token_pricing.empty();token_pricing.web_search(e,{'web_search_requests':0});token_pricing.web_search(e,{'web_search_requests':3})
        self.assertEqual((e['nanoUsd'],e['toolRequests'],e['priced']),(30000000,3,2))
        self.assertEqual(e['models']['Web検索ツール']['calls'],3)

    def test_search_telemetry_uses_billable_usage_not_output_events(self):
        actor={'externalSearchEnabled':True,'externalSearchTopics':'科学','externalSearchDomains':[]}
        data={'output':[{'type':'web_search_call','status':'completed'}]*5 + [{'type':'message','content':[{'type':'output_text','text':'要点','annotations':[{'type':'url_citation','url':'https://example.com/news','title':'公式'}]}]}],'usage':{'input_tokens':10,'output_tokens':3},'tool_usage':{'web_search':{'num_requests':2}}}
        with patch.object(service,'request_openai',return_value=data):
            _,value=service.search_specialty(actor,'gpt-5.6-luna',datetime.now(timezone.utc))
        self.assertEqual(value['web_search_requests'],2)
        self.assertEqual(value['model'],'gpt-5.6-luna')
        del data['tool_usage']
        with patch.object(service,'request_openai',return_value=data):
            self.assertNotIn('web_search_requests',service.search_specialty(actor,'gpt-5.6-luna',datetime.now(timezone.utc))[1])

    def test_legacy_image_gets_are_bounded_and_zero_is_not_assumed(self):
        at='2026-11-01T01:00:00.000000+00:00'
        items=[{'pk':'POSTS','sk':at+'#'+str(i),'id':str(i),'createdAt':at,'personaId':'a','images':[{}]} for i in range(101)]
        class Table:
            def query(self,**args):
                return {'Items':items if args['ExpressionAttributeValues'][':pk']=='POSTS' else []}
        with patch.object(service,'services',return_value=(Table(),None,None)), patch.object(service,'catalog',return_value=[]), patch.object(service,'get',return_value={}) as get:
            value=usage.summary(service,'month',datetime(2026,11,20,tzinfo=timezone.utc))
        self.assertEqual(get.call_count,100)
        self.assertTrue(value['imageLookupsTruncated'])
        self.assertEqual(value['items'][0]['costBreakdown']['images']['unpriced'],101)
