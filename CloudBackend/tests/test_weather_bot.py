import copy
import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from moto import mock_aws
import test_backend as fixture
import service
import weather_bot as w
from domain import Invalid
from register_weather_persona import entries
from persona_backup import project
NOW = datetime(2026,11,23,3,5,tzinfo=timezone.utc)

def view():
    return dict(temp=15.0, humidity=60, wind=2.0, apparent=w.apparent(15,60,2), weather='晴れ', pop=20,
        period=(NOW.replace(hour=3,minute=0),NOW.replace(hour=9,minute=0)), observed=NOW-timedelta(minutes=15), issued=NOW-timedelta(hours=1), checked=NOW, observationUrl=w.BASE+'amedas/data/point/44132/20261123_12.json')
def response(text='長袖に薄手の上着を重ねるのが目安です。'):
    return dict(status='completed',usage={},output=[dict(type='message',content=[dict(type='output_text',text=json.dumps({'clothing':text}))])])
def data(now=NOW):
    local=now.astimezone(w.JST);start=local.replace(hour=12,minute=0,second=0)
    forecast=[dict(reportDatetime=(now-timedelta(hours=1)).isoformat(),timeSeries=[
        dict(timeDefines=[start.isoformat()],areas=[dict(area=dict(code='130010'),weathers=['晴れ'])]),
        dict(timeDefines=[start.isoformat()],areas=[dict(area=dict(code='130010'),pops=['20'])])])]
    return {w.FORECAST:json.dumps(forecast),w.LATEST:(local-timedelta(minutes=5)).isoformat(),
        w.BASE+'amedas/data/point/44132/20261123_12.json':json.dumps({(local-timedelta(minutes=5)).strftime('%Y%m%d%H%M%S'):dict(temp=[15,0],humidity=[60,0],wind=[2,0])})}
class WeatherTests(unittest.TestCase):
    def test_source_period_quality_and_missing(self):
        rows=data();a=w.snapshot(NOW, rows.__getitem__)
        self.assertEqual(a['pop'],20);self.assertEqual(a['temp'],15)
        rows[w.BASE+'amedas/data/point/44132/20261123_12.json']=rows[w.BASE+'amedas/data/point/44132/20261123_12.json'].replace('[60, 0]','[60, 1]')
        a=w.snapshot(NOW, rows.__getitem__);self.assertIsNone(a['humidity']);self.assertIsNone(a['apparent'])
        rows[w.LATEST]=(NOW-timedelta(hours=2)).isoformat()
        with self.assertRaises(Invalid):w.snapshot(NOW,rows.__getitem__)
    def test_future_forecast_keeps_time_context_for_advice(self):
        rows=data();forecast=json.loads(rows[w.FORECAST])
        tomorrow=NOW+timedelta(days=1)
        forecast[0]['timeSeries'][0]['timeDefines'].append(tomorrow.isoformat())
        forecast[0]['timeSeries'][0]['areas'][0]['weathers'].append('雨')
        forecast[0]['timeSeries'][1]['timeDefines']=[(NOW+timedelta(hours=1)).isoformat()]
        rows[w.FORECAST]=json.dumps(forecast)
        current=w.snapshot(NOW,rows.__getitem__)
        self.assertEqual(current['outlook'][1]['weather'],'雨')
        def answer(payload):
            supplied=json.loads(payload['input'])
            self.assertIn('period',supplied)
            self.assertEqual(len(supplied['outlook']),2)
            self.assertIn('1時間後の雨',payload['instructions'])
            return response()
        self.assertNotIn('次の予報時間帯',w.generate(current,'mock',answer)['body'])
    def test_action_first_compact_body_and_internal_evidence(self):
        current=view();current['weather']='晴れ のち くもり'
        result=w.generate(current,'mock',lambda p:response())
        self.assertTrue(result['body'].startswith('本日12時ごろ｜☀️ → ☁️'))
        self.assertIn('体感は',result['body']);self.assertIn('長袖',result['body'])
        for detail in ('日本時間','11/23','北の丸公園','観測','出典'):
            self.assertNotIn(detail,result['body'])
        header = result['body'].splitlines()[0]
        for fact in ('気温15℃', '湿度60%', '降水確率20%（12〜18時）'):
            self.assertIn(fact, header)
        self.assertEqual(json.loads(result['sources'][0]['excerpt'])['humidity'],60)
        current['apparent']=None
        self.assertNotIn('体感',w.generate(current,'mock',lambda p:response())['body'])
        for text in ('99℃です','', 'https://evil.test', 'あ'*181):
            with self.assertRaises(Invalid):w.generate(view(),'mock',lambda p:response(text))
    def test_header_zero_missing_and_next_day_rain_period(self):
        current=view();current.update(temp=None,humidity=None,apparent=None,pop=0,
            period=(NOW.replace(hour=15,minute=0),NOW.replace(hour=21,minute=0)))
        header=w.generate(current,'mock',lambda p:response())['body'].splitlines()[0]
        self.assertIn('気温不明｜湿度不明｜降水確率0%（明日0〜6時）',header)
        current.update(pop=0,period=(NOW.replace(hour=9,minute=0),NOW.replace(hour=15,minute=0)))
        self.assertIn('降水確率0%（18〜24時）',w.generate(current,'mock',lambda p:response())['body'])
        current.update(pop=None,period=None)
        self.assertIn('降水確率不明',w.generate(current,'mock',lambda p:response())['body'])
    def test_role_backup_and_no_news_or_images(self):
        item=entries(NOW)[0];self.assertEqual(item['id'],w.ACTOR_ID);self.assertEqual(project(item)['accountRole'],'bot');self.assertFalse(item['generateImages']);self.assertFalse(item['externalSearchEnabled'])
    def test_apparent_uses_humidity_and_wind(self):
        self.assertAlmostEqual(w.apparent(20,50,2),18.4,places=1)
        self.assertLess(w.apparent(20,50,5),w.apparent(20,50,2));self.assertIsNone(w.apparent(20,None,2))
@mock_aws
class WorkerTests(unittest.TestCase):
    setUp=fixture.BackendTests.setUp
    tearDown=fixture.BackendTests.tearDown
    request=fixture.BackendTests.request
    app_request=fixture.BackendTests.app_request
    prepare=fixture.BackendTests.prepare
    def ready(self):
        self.prepare();self.table.put_item(Item=entries(NOW)[0]);self.table.put_item(Item=dict(pk='PERSONA_FOLLOWS',sk=w.ACTOR_ID,following=True));return service.get('SYSTEM','SETTINGS')
    def test_hourly_once_and_next_hour(self):
        config=self.ready()
        with patch.object(w,'snapshot',return_value=view()),patch.object(service,'_request_openai_response',return_value=response()) as ai:
            self.assertEqual(w.run(service,config,NOW,NOW)['state'],'posted')
            self.assertEqual(w.run(service,config,NOW+timedelta(minutes=5),NOW+timedelta(minutes=5))['state'],'duplicate_or_limit')
            self.assertEqual(w.run(service,config,NOW+timedelta(hours=1),NOW+timedelta(hours=1))['state'],'posted');self.assertEqual(ai.call_count,2)
        self.assertEqual(len(service.catalog('POSTS')),2);self.assertEqual(service.get('SYSTEM','WORKER_LEASE')['leaseUntil'],0)
    def test_unfollow_stop_limit_and_failure_no_post(self):
        config=self.ready();self.table.put_item(Item=dict(pk='PERSONA_FOLLOWS',sk=w.ACTOR_ID,following=False))
        self.assertEqual(w.run(service,config,NOW,NOW)['state'],'no_weather_bot')
        self.table.put_item(Item=dict(pk='PERSONA_FOLLOWS',sk=w.ACTOR_ID,following=True))
        with patch.object(w,'snapshot',side_effect=Invalid('古いデータ')),patch.object(service,'_request_openai_response') as ai:
            self.assertEqual(w.run(service,config,NOW,NOW)['state'],'failed');ai.assert_not_called()
        self.assertEqual(service.catalog('POSTS'),[])
        self.table.put_item(Item=dict(pk='DAILY',sk='2026-11-23',attempts=config['dailyLimit']))
        self.assertEqual(w.run(service,config,NOW+timedelta(hours=1),NOW+timedelta(hours=1))['state'],'duplicate_or_limit')
    def test_worker_night_weather_continues(self):
        self.ready();night=NOW.replace(hour=18)
        with patch.object(service,'datetime') as clock,patch.object(w,'snapshot',return_value=view()),patch.object(service,'_request_openai_response',return_value=response()):
            clock.now.return_value=night;clock.fromisoformat.side_effect=datetime.fromisoformat
            self.assertEqual(service.worker(dict(scheduledAt=night.isoformat()),None)['state'],'quiet_hours')
        self.assertEqual(len(service.catalog('POSTS')),1)

    def test_unfollow_during_generation_cancels_save(self):
        config=self.ready()
        def answer(payload,timeout=50):
            self.table.put_item(Item=dict(pk='PERSONA_FOLLOWS',sk=w.ACTOR_ID,following=False))
            return response()
        with patch.object(w,'snapshot',return_value=view()),patch.object(service,'_request_openai_response',side_effect=answer):
            self.assertEqual(w.run(service,config,NOW,NOW)['state'],'failed')
        self.assertEqual(service.catalog('POSTS'),[])
        self.assertEqual(service.get('SYSTEM','WORKER_LEASE')['leaseUntil'],0)
