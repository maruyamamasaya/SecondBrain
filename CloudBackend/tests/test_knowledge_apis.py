import json
import sys
import unittest
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import public_feeds as feeds
import knowledge_apis as api
from register_books_cosmos_personas import entries
from moto import mock_aws
import boto3
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

NOW = datetime(2026, 11, 23, 6, tzinfo=timezone.utc)
BOOK = next(s for s in feeds.SOURCES if s['id'] == 'openlibrary-recent')
NASA = next(s for s in feeds.SOURCES if s['id'] == 'nasa-apod')

def book(**kw):
    return dict(dict(key='/works/OL123W', title='Learning', author_name=['Author'],
                     first_publish_year=2026, subject=['Psychology']), **kw)

def apod(**kw):
    return dict(dict(title='Dark nebula', date='2026-11-23',
                     permalink='https://science.nasa.gov/image-article/test/', explanation='Dust absorbs light.'), **kw)

class KnowledgeTests(unittest.TestCase):
    def test_rolling_query_excludes_future_years_and_prefers_new(self):
        for year in [2026, 2027]:
            query = parse_qs(urlsplit(api.request_source(BOOK, NOW.replace(year=year))['url']).query)
            self.assertIn(f'[{year-2} TO {year}]', query['q'][0])
            self.assertEqual(query['sort'], ['new'])
            self.assertEqual(query['lang'], ['ja'])

    def test_book_year_quality_safe_identity_and_order(self):
        rows = [book(first_publish_year=2024, key='/works/OL1W'), book(), book(),
                book(first_publish_year=2023), book(first_publish_year=2027),
                book(first_publish_year=True), book(author_name=[]),
                book(key='https://evil.test/'), book(key='/works/OL123M')]
        result = feeds.parse(json.dumps({'docs': rows}), BOOK, NOW)
        self.assertEqual([i['publishedAt'][:4] for i in result], ['2026', '2024'])
        self.assertIn('月日・発売済みか・日本語版・本文内容は未確認', result[0]['excerpt'])
        self.assertEqual(result[0]['publicationPrecision'], 'year')

    def test_nasa_rejects_future_old_wrong_host_and_missing_explanation(self):
        rows=[apod(), apod(), apod(date='2026-11-24'), apod(date='2026-10-01'),
              apod(permalink='https://evil.test/a'), apod(explanation=''), apod(date='invalid')]
        result=feeds.parse(json.dumps(rows), NASA, NOW)
        self.assertEqual(len(result), 1)
        self.assertIn('撮影日・発見日ではない', result[0]['excerpt'])
        for payload in [{}, {'docs': None}]:
            with self.assertRaises(ValueError): feeds.parse(json.dumps(payload), BOOK, NOW)

    def test_people_are_stable_distinct_and_api_only(self):
        people=entries(NOW)
        self.assertEqual([p['id'] for p in people], [p['id'] for p in entries()])
        self.assertEqual(len(set(p['id'] for p in people)), 2)
        for p in people:
            self.assertFalse(p['externalSearchEnabled'])
            self.assertFalse(p['generateImages'])
            self.assertIn('背景知識', p['instructions'])
            self.assertLessEqual(len(p['displayTitle']), 10)
            self.assertLessEqual(len(p['introduction']), 18)
            self.assertTrue(set(p['publicFeedSourceIds']) <= {s['id'] for s in feeds.SOURCES})

# 共有キャッシュから生成用の参照へ渡る境界を実DBモックで確認。
@mock_aws
class KnowledgeReferencesTests(unittest.TestCase):
    def setUp(self):
        self.table = boto3.resource('dynamodb', region_name='ap-northeast-1').create_table(
            TableName='knowledge-test', KeySchema=[{'AttributeName':'pk','KeyType':'HASH'}, {'AttributeName':'sk','KeyType':'RANGE'}],
            AttributeDefinitions=[{'AttributeName':'pk','AttributeType':'S'}, {'AttributeName':'sk','AttributeType':'S'}],
            BillingMode='PAY_PER_REQUEST')

    def test_api_cache_to_prompt_and_failure_excludes_old_data(self):
        with patch.object(feeds, 'SOURCES', [BOOK, NASA]):
            raw=lambda s,o:(json.dumps({'docs':[book()]} if s['id']==BOOK['id'] else [apod()]).encode(), {})
            self.assertEqual(feeds.refresh(self.table, NOW, raw)['checked'], 2)
            refs=feeds.references(self.table, entries(NOW)[0], NOW)
            self.assertEqual(len(refs),1)
            self.assertTrue(refs[0]['id'].startswith('feed-openlibrary-recent-'))
            self.assertIn('初刊年（登録情報）: 2026', refs[0]['excerpt'])
            self.assertNotIn('発表: 2026-01-01', refs[0]['excerpt'])
            self.table.update_item(Key={'pk':'PUBLIC_FEEDS','sk':BOOK['id']},
                UpdateExpression='SET #s=:s',ExpressionAttributeNames={'#s':'state'},ExpressionAttributeValues={':s':'failed'})
            self.assertEqual(feeds.references(self.table,entries(NOW)[0],NOW),[])

import test_backend as backend
import service

@mock_aws
class KnowledgeWorkerTests(unittest.TestCase):
    setUp = backend.BackendTests.setUp
    tearDown = backend.BackendTests.tearDown
    request = backend.BackendTests.request
    app_request = backend.BackendTests.app_request
    prepare = backend.BackendTests.prepare

    def test_missing_api_does_not_call_openai_or_save_post(self):
        self.prepare()
        self.table.update_item(Key={'pk':'PERSONAS','sk':self.actor_id},
            UpdateExpression='SET publicFeedSourceIds=:ids', ExpressionAttributeValues={':ids':['nasa-apod']})
        with patch.object(feeds,'references',return_value=[]), patch.object(service,'call_openai') as call, patch.object(service,'search_specialty') as search:
            result=service.worker({'scheduledAt':self.now.isoformat()},None)
        self.assertEqual(result['errorCode'],'knowledge_api_unavailable')
        call.assert_not_called();search.assert_not_called()
        self.assertEqual(self.request('GET','/v1/posts')[1]['items'],[])

    def test_api_facts_and_background_instructions_reach_generation_and_saved_sources(self):
        self.prepare()
        persona=entries(self.now)[0]
        self.table.update_item(Key={'pk':'PERSONAS','sk':self.actor_id},
            UpdateExpression='SET publicFeedSourceIds=:ids, instructions=:text, topics=:topics',
            ExpressionAttributeValues={':ids':persona['publicFeedSourceIds'],':text':persona['instructions'],':topics':persona['topics']})
        with patch.object(feeds,'SOURCES',[BOOK]):
            feeds.refresh(self.table,self.now,lambda s,o:(json.dumps({'docs':[book()]}).encode(),{}))
            with patch.object(service,'search_specialty') as search, patch.object(service,'call_openai',return_value=('書誌の紹介。\n背景知識：学習には反復が役立ちます。',{})) as call:
                result=service.worker({'scheduledAt':self.now.isoformat()},None)
        self.assertEqual(result['state'],'posted')
        search.assert_not_called()
        self.assertIn('背景知識',call.call_args[0][2])
        self.assertIn('Learning',call.call_args[0][2])
        post=self.request('GET','/v1/posts')[1]['items'][0]
        self.assertTrue(post['sources'][0]['url'].startswith('https://openlibrary.org/works/'))
