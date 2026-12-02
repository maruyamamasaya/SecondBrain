import json
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import public_feeds as f
from moto import mock_aws
import boto3

NOW = datetime(2026, 11, 20, 3, tzinfo=timezone.utc)
SOURCE = dict(id='test', name='テスト', url='https://example.com/rss', hosts=['example.com'], topics=['育児', '赤ちゃん'], intervalSeconds=3600, freshSeconds=7200, maxAgeSeconds=86400)

def xml(title='赤ちゃんの新しい育児用品', link='https://example.com/product', date=None):
    return ('<rss><channel><item><title>' + title + '</title><link>' + link + '</link><pubDate>' + (date or NOW.isoformat()) + '</pubDate><description>&lt;b&gt;製品案内&lt;/b&gt;</description></item></channel></rss>').encode()

class ParseTests(unittest.TestCase):
    def test_gzip_feed_is_bounded_after_decompression(self):
        import gzip
        from unittest.mock import MagicMock
        response = MagicMock()
        response.headers = {}
        response.read.return_value = gzip.compress(xml())
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = response
        with patch.object(f, 'build_opener', return_value=opener):
            raw, _ = f.fetch(SOURCE, {})
            self.assertEqual(raw, xml())
            response.read.return_value = gzip.compress(b'x' * 101)
            with patch.object(f, 'MAX_BYTES', 100):
                with self.assertRaises(ValueError): f.fetch(SOURCE, {})

    def test_untrusted_links_dates_and_xml_are_rejected(self):
        for link in ['https://evil.test/a', 'https://example.com@evil.test/a', 'javascript:alert(1)', 'https://example.com:444/a']:
            self.assertEqual(f.parse(xml(link=link), SOURCE, NOW), [])
        for date in ['unknown', '2026-11-18T00:00:00Z', '2026-11-21T00:00:00Z', '2026-11-20']:
            self.assertEqual(f.parse(xml(date=date), SOURCE, NOW), [])
        with self.assertRaises(ValueError): f.parse(b'<!DOCTYPE rss [<!ENTITY e "x">]><rss/>', SOURCE, NOW)
        with self.assertRaises(ValueError): f.parse(b'<html/>', SOURCE, NOW)
        item=f.parse(xml(), SOURCE, NOW)[0]
        self.assertEqual(item['excerpt'], '製品案内')
        self.assertEqual(f.parse(xml(link='http://example.com/product'), SOURCE, NOW)[0]['url'], 'https://example.com/product')

    def test_atom_rdf_bounds_and_dedup(self):
        atom=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Update</title><link href="https://example.com/x"/><updated>2026-11-20T01:00:00Z</updated></entry></feed>'
        self.assertEqual(len(f.parse(atom,SOURCE,NOW)),1)
        rdf=b'<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/"><item><title>Update</title><link>https://example.com/x</link><dc:date>2026-11-20T01:00:00Z</dc:date></item></rdf:RDF>'
        self.assertEqual(len(f.parse(rdf,SOURCE,NOW)),1)
        root='<rss>'+''.join('<item><title>'+('長'*300)+'</title><link>https://example.com/'+str(i)+'</link><pubDate>'+NOW.isoformat()+'</pubDate></item>' for i in range(30))+'</rss>'
        items=f.parse(root.encode(),SOURCE,NOW)
        self.assertEqual(len(items),8);self.assertEqual(len(items[0]['title']),160)

    def test_official_json_adapters(self):
        for fmt,payload in [('pokemon',{'results':[{'title':'新しいグッズ','full_uniq':'https://example.com/x','start_date':'2026.11.20','txt_1':'発売予定'}]}),('pigeon',{'items':[{'title':'哺乳瓶','permalink':'/x','date':'2026.11.20','category':'商品・サービス','summary':'案内\x0b'}]})]:
            result=f.parse(json.dumps(payload).encode(),{**SOURCE,'format':fmt},NOW)
            self.assertEqual(len(result),1)
            self.assertIn('+00:00',result[0]['publishedAt'])

@mock_aws
class CacheTests(unittest.TestCase):
    def setUp(self):
        self.patch=patch.object(f,'SOURCES',[SOURCE]);self.patch.start();self.addCleanup(self.patch.stop)
        self.table=boto3.resource('dynamodb',region_name='ap-northeast-1').create_table(TableName='test',KeySchema=[{'AttributeName':'pk','KeyType':'HASH'},{'AttributeName':'sk','KeyType':'RANGE'}],AttributeDefinitions=[{'AttributeName':'pk','AttributeType':'S'},{'AttributeName':'sk','AttributeType':'S'}],BillingMode='PAY_PER_REQUEST')

    def test_monitoring_selects_only_assigned_feeds_and_keeps_ten_minute_interval(self):
        fast = {**SOURCE, 'id': 'shinagawa-alert'}
        calls = []
        def reader(source, old):
            calls.append(source['id'])
            return xml(), {}
        with patch.object(f, 'SOURCES', [fast, SOURCE]):
            f.refresh(self.table, NOW, reader=reader, source_ids={'shinagawa-alert'}, interval_seconds=600)
            self.assertEqual(calls, ['shinagawa-alert'])
            self.assertEqual(f.refresh(self.table,NOW+timedelta(minutes=9),reader=reader)['notDue'],1)
            # 通常の15分取得側も監視対象の次回を1時間後に戻さない。
            f.refresh(self.table,NOW+timedelta(minutes=10),reader=reader)
            row=self.table.get_item(Key={'pk':'PUBLIC_FEEDS','sk':'shinagawa-alert'})['Item']
            self.assertEqual(int(row['nextAttempt']),int((NOW+timedelta(minutes=20)).timestamp()))

    def test_shared_interval_304_failure_and_expiry(self):
        calls=[]
        def reader(source,old): calls.append(old);return xml(),{'etag':'v1'}
        self.assertEqual(f.refresh(self.table,NOW,reader)['checked'],1)
        self.assertEqual(f.refresh(self.table,NOW+timedelta(minutes=1),reader)['notDue'],1)
        self.assertEqual(len(calls),1)
        self.assertEqual(f.refresh(self.table,NOW+timedelta(hours=1),lambda s,o:(None,{}))['checked'],1)
        self.assertEqual(f.records(self.table)['test']['etag'],'v1')
        def fail(s,o):raise ValueError('private response')
        self.assertEqual(f.refresh(self.table,NOW+timedelta(hours=2),fail)['failed'],1)
        self.assertEqual(len(f.snapshot(self.table,NOW+timedelta(hours=2))['sources'][0]['items']),1)
        self.assertEqual(f.references(self.table,{'topics':'育児'},NOW+timedelta(hours=2)),[])
        self.assertTrue(f.snapshot(self.table,NOW+timedelta(hours=4))['sources'][0]['stale'])

    def test_relevant_only_short_and_disabled(self):
        f.refresh(self.table,NOW,lambda s,o:(xml(),{}))
        refs=f.references(self.table,{'topics':'育児 赤ちゃん'},NOW)
        self.assertEqual(len(refs),1);self.assertLessEqual(len(refs[0]['excerpt']),500)
        self.assertEqual(f.references(self.table,{'topics':'宇宙'},NOW),[])
        self.table.put_item(Item={'pk':'SYSTEM','sk':'PUBLIC_FEED_SETTINGS','enabled':False})
        with patch.object(f,'fetch',side_effect=AssertionError('HTTP禁止')):
            self.assertEqual(f.refresh(self.table,NOW)['state'],'disabled')
        self.assertEqual(f.references(self.table,{'topics':'育児'},NOW),[])

    def test_failure_codes_preserve_cache_exclude_messages_and_clear_on_recovery(self):
        from urllib.error import HTTPError, URLError
        f.refresh(self.table, NOW, lambda s, o: (xml(), {}))
        def denied(s, o):
            raise HTTPError('https://example.com/?secret=private', 403, 'private response', {}, None)
        f.refresh(self.table, NOW + timedelta(hours=1), denied)
        value = f.snapshot(self.table, NOW + timedelta(hours=1))['sources'][0]
        self.assertEqual(value['errorCode'], 'http_403')
        self.assertEqual(len(value['items']), 1)
        self.assertNotIn('private', json.dumps(value))
        self.assertEqual(f.failure_code(URLError(TimeoutError('private'))), 'timeout')
        self.assertEqual(f.failure_code(ValueError('private')), 'invalid_response')
        f.refresh(self.table, NOW + timedelta(hours=2), lambda s, o: (xml(), {}))
        value = f.snapshot(self.table, NOW + timedelta(hours=2))['sources'][0]
        self.assertEqual(value['state'], 'ok')
        self.assertIsNone(value['errorCode'])
        self.assertIsNone(value['lastErrorAt'])

    def test_rate_limit_uses_only_fresh_verified_cache_for_normal_sources(self):
        from urllib.error import HTTPError
        f.refresh(self.table, NOW, lambda s, o: (xml(), {}))
        def limited(s, o):raise HTTPError('https://example.com', 429, 'limited', {}, None)
        f.refresh(self.table, NOW + timedelta(hours=1), limited)
        value = f.snapshot(self.table, NOW + timedelta(hours=1))['sources'][0]
        self.assertEqual(value['state'], 'cached')
        self.assertEqual(value['lastFetchState'], 'failed')
        self.assertEqual(value['errorCode'], 'http_429')
        self.assertEqual(value['checkedAt'], NOW.isoformat())
        self.assertEqual(len(f.references(self.table, {'topics':'育児'}, NOW + timedelta(hours=1))), 1)
        self.assertEqual(f.references(self.table, {'topics':'育児'}, NOW + timedelta(hours=3)), [])

    def test_two_references_and_per_persona_source_boundary(self):
        sources=[{**SOURCE, 'id':str(i), 'name':'媒体'+str(i)} for i in range(4)]
        with patch.object(f,'SOURCES',sources):
            f.refresh(self.table,NOW,lambda source,old:(xml(title='育児用品'+source['id'],link='https://example.com/'+source['id']),{}))
            refs=f.references(self.table,{'topics':'育児'},NOW)
            self.assertEqual(len(refs),2)
            self.assertTrue(all(len(r['excerpt'])<=500 for r in refs))
            refs=f.references(self.table,{'topics':'育児','publicFeedSourceIds':['1']},NOW)
            self.assertEqual(len(refs),1);self.assertIn('feed-1-',refs[0]['id'])
            self.assertEqual(f.references(self.table,{'topics':'育児','publicFeedSourceIds':[]},NOW),[])

    def test_rejected_top_references_do_not_hide_other_unpublished_items(self):
        raw = ('<rss><channel>' + ''.join('<item><title>育児用品'+str(i)+'</title><link>https://example.com/'+str(i)+'</link><pubDate>'+NOW.isoformat()+'</pubDate><description>確認済みの情報</description></item>' for i in range(4)) + '</channel></rss>').encode()
        f.refresh(self.table, NOW, lambda s, o: (raw, {}))
        top = f.references(self.table, {'topics':'育児'}, NOW)
        used = {r['url'] for r in top}
        refs = f.references(self.table, {'topics':'育児'}, NOW, available=lambda r: r['url'] not in used)
        self.assertEqual(len(refs), 2)
        self.assertFalse(used & {r['url'] for r in refs})

    def test_registration_is_atomic_counted_and_idempotent(self):
        import contextlib, io
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
        import register_public_personas as registration
        self.table.put_item(Item={'pk':'SYSTEM','sk':'PERSONA_COUNT','personaCount':35})
        args=['register_public_personas.py','--profile','test','--account','123456789012','--table','test','--apply']
        credentials=json.dumps({'AccessKeyId':'test','SecretAccessKey':'test','SessionToken':'test'})
        with patch.object(sys,'argv',args), patch.object(registration.subprocess,'check_output',return_value=credentials), contextlib.redirect_stdout(io.StringIO()):
            registration.main(); registration.main()
        count=self.table.get_item(Key={'pk':'SYSTEM','sk':'PERSONA_COUNT'})['Item']['personaCount']
        self.assertEqual(count,45)
        for item in registration.entries(NOW):
            self.assertEqual(self.table.get_item(Key={'pk':'PERSONAS','sk':item['id']})['Item']['revision'],1)

    def test_worker_uses_shared_cache_without_search_or_generation(self):
        import service
        with patch.object(service,'services',return_value=(self.table,None,None)), patch.object(f,'fetch',return_value=(xml(),{})):
            result=service.worker({'kind':'public-feeds','scheduledAt':datetime.now(timezone.utc).isoformat()},None)
        self.assertEqual(result['state'],'checked')

class PersonaCatalogTests(unittest.TestCase):
    def test_ten_stable_personas_have_bounded_sources_and_no_paid_search(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
        from register_public_personas import entries
        first, second = entries(NOW), entries(NOW + timedelta(days=1))
        self.assertEqual(len(first), 10)
        self.assertEqual([i['id'] for i in first], [i['id'] for i in second])
        for item in first:
            self.assertFalse(item['externalSearchEnabled'])
            self.assertFalse(item['generateImages'])
            self.assertEqual(item['documentIds'], [])
            self.assertTrue(set(item['publicFeedSourceIds']) <= {s['id'] for s in f.SOURCES})
            self.assertEqual(json.loads(item['archive'])['persona']['id'], item['id'])
