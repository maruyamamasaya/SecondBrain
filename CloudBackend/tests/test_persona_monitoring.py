import copy
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import test_backend as backend
from moto import mock_aws
import persona_monitoring as m
import service


@mock_aws
class MonitoringTests(unittest.TestCase):
    def setUp(self):
        backend.BackendTests.setUp(self)
        refresh = patch.object(m.public_feeds, 'refresh', return_value={'state':'checked'})
        refresh.start();self.addCleanup(refresh.stop)
    tearDown = backend.BackendTests.tearDown
    request = backend.BackendTests.request
    app_request = backend.BackendTests.app_request
    prepare = backend.BackendTests.prepare
    tick = backend.BackendTests.tick

    def setup_target(self):
        self.actor_id = '4551c5cf-81fc-5c7e-b048-da30b84368b5'
        self.prepare()
        self.table.update_item(Key={'pk':'PERSONAS','sk':self.actor_id},
            UpdateExpression='SET publicFeedSourceIds = :ids, accountRole = :role',
            ExpressionAttributeValues={':ids':['shinagawa-alert'], ':role':'editorial'})

    def feed(self, title='品川区に大雨特別警報', **changes):
        item = dict(id='item', title=title, url='https://www.jma.go.jp/a',
                    excerpt='品川区に発表', publishedAt=self.now.isoformat(), sha256='hash')
        item.update(changes)
        return dict(enabled=True, sources=[dict(id='shinagawa-alert',name='気象庁',
            hosts=['www.jma.go.jp'],stale=False,state='ok',checkedAt=self.now.isoformat(),items=[item])])

    def test_one_normal_success_per_jst_day_without_paid_work_on_skip(self):
        self.setup_target()
        self.assertEqual(self.tick()[0]['state'], 'posted')
        result, generate = self.tick('別の内容')
        self.assertEqual(result['state'], 'daily_limit')
        generate.assert_not_called()
        self.assertEqual(len(service.catalog('POSTS')), 1)
        self.assertTrue(m.normal_posted(service, self.actor_id, self.now))
        self.assertFalse(m.normal_posted(service, self.actor_id, self.now + timedelta(days=1)))

    def test_preexisting_success_is_counted_and_skips_do_not_consume_quota(self):
        self.setup_target()
        self.assertEqual(self.tick('')[0]['state'], 'skipped')
        self.assertFalse(m.normal_posted(service, self.actor_id, self.now))
        self.table.put_item(Item={'pk':'PERSONA_HISTORY','sk':self.actor_id,
            'items':[{'body':'配布前の成功','id':'old','createdAt':self.now.isoformat()}]})
        self.assertTrue(m.normal_posted(service, self.actor_id, self.now))
        before = datetime(2026,11,19,14,59,tzinfo=timezone.utc)
        after = before + timedelta(minutes=1)
        self.assertNotEqual(m.day_key(self.actor_id,before), m.day_key(self.actor_id,after))

    def test_urgent_is_official_fresh_regional_and_specific(self):
        self.setup_target()
        actor=service.get('PERSONAS',self.actor_id)
        self.assertEqual(len(m.urgent_items(actor,self.feed(),self.now)),1)
        for title, values in [('気象警報・注意報',{}),('訓練 品川区に大雨特別警報',{}),
                ('品川区に大雨特別警報',{'publishedAt':(self.now-timedelta(hours=3)).isoformat()}),
                ('品川区に大雨特別警報',{'url':'https://evil.example/a'}),
                ('品川区に大雨特別警報',{'publishedAt':(self.now+timedelta(minutes=1)).isoformat()})]:
            self.assertEqual(m.urgent_items(actor,self.feed(title,**values),self.now),[])
        for edit in [('stale',True),('state','failed'),('state','cached'),('id','kagoshima-alert')]:
            view=self.feed();view['sources'][0][edit[0]]=edit[1]
            self.assertEqual(m.urgent_items(actor,view,self.now),[])
        self.assertEqual(m.urgent_items({**actor,'publicFeedSourceIds':[]},self.feed(),self.now),[])

    def test_urgent_bypasses_daily_cap_rest_and_preflight_but_is_once(self):
        self.setup_target()
        self.assertEqual(self.tick('通常の案内')[0]['state'],'posted')
        cursor_before = service.get('SYSTEM', 'NORMAL_ROTATION')
        self.table.put_item(Item={'pk':'PERSONA_REST','sk':self.actor_id,'until':int(self.now.timestamp())+3600})
        actor=service.get('PERSONAS',self.actor_id)
        event=m.urgent_items(actor,self.feed(),self.now)[0]
        later = self.now + timedelta(minutes=5)
        class Later(datetime):
            @classmethod
            def now(cls, tz=None):return later
        with patch.object(service, 'datetime', Later), patch.object(m,'check',return_value={'pending':[event]}),patch.object(service,'call_openai',return_value=('品川区に大雨特別警報が発表されました。公式情報を確認してください。',{})),patch.object(service.news_images,'enrich',side_effect=lambda refs,*a,**kw:refs):
            self.assertEqual(service.worker({'scheduledAt':later.isoformat()},None)['state'],'posted')
        self.assertTrue(service.get('MONITOR_URGENT_USED',event['eventId']))
        self.assertIsNone(m.pending(service,{'pending':[event]},[actor],self.now))
        self.assertEqual(len(service.catalog('POSTS')),2)
        self.assertEqual(service.get('SYSTEM', 'NORMAL_ROTATION'), cursor_before)

    def test_commit_is_atomic_and_duplicate_urgent_rejected(self):
        self.setup_target()
        event=m.urgent_items(service.get('PERSONAS',self.actor_id),self.feed(),self.now)[0]
        service.transaction(m.commit(self.actor_id,self.now,event))
        with self.assertRaises(Exception):service.transaction(m.commit(self.actor_id,self.now,event))
        self.assertFalse(m.normal_posted(service,self.actor_id,self.now))

    def test_ten_minute_check_is_separate_from_generation_and_respects_follow(self):
        self.setup_target()
        with patch.object(m.public_feeds,'snapshot',return_value=self.feed()) as snapshot,patch.object(service,'call_openai') as generate:
            first=m.check(service,self.now)
            second=m.check(service,self.now+timedelta(minutes=1))
            self.assertEqual(first['checkedAt'],second['checkedAt'])
            self.assertEqual(snapshot.call_count,1)
            self.assertEqual(len(first['pending']),1)
            m.check(service,self.now+timedelta(minutes=10))
            self.assertEqual(snapshot.call_count,2)
            generate.assert_not_called()
        self.app_request('PUT','/v1/app/personas/'+self.actor_id+'/follow',{'following':False})
        with patch.object(m.public_feeds,'snapshot',return_value=self.feed()):
            latest=m.check(service,self.now+timedelta(minutes=20))
        self.assertEqual(latest['pending'],[])
        self.assertEqual(latest['personas'][0]['state'],'paused')

    def test_monitoring_api_requires_owner_admin_and_detects_stale(self):
        self.assertEqual(self.request('GET','/v1/monitoring',subject='other')[0],403)
        self.assertEqual(self.app_request('GET','/v1/monitoring')[0],403)
        code,value=self.request('GET','/v1/monitoring')
        self.assertEqual(code,200);self.assertTrue(value['stale'])
        self.assertFalse(any(k in value for k in ('pk','sk','pending')))

    def test_paused_source_is_not_a_failure_in_new_or_saved_monitoring(self):
        paused = dict(id='open-data-estat', disabled=True, pauseReason='e-Stat appID未登録')
        feeds = self.feed()
        feeds['sources'] += [{**paused, 'state':'waitingKey', 'stale':True},
            dict(id='open-data-loc', state='failed', stale=True, errorCode='http_403')]
        with patch.object(m.public_feeds, 'snapshot', return_value=feeds):
            value = m.check(service, self.now)
        self.assertEqual(value['feedFailures'], ['open-data-loc'])
        self.assertEqual(value['feedPaused'], [{'id':'open-data-estat', 'reason':'e-Stat appID未登録'}])
        self.assertEqual(value['feedFailureDetails'][0]['errorCode'], 'http_403')
        self.table.put_item(Item={'pk':'SYSTEM', 'sk':'MIO_MONITOR',
            'feedFailures':['open-data-estat','open-data-loc'], 'checkedAt':self.now.isoformat()})
        with patch.object(m.public_feeds, 'SOURCES', [paused]):
            value = m.status(service, self.now)
        self.assertEqual(value['feedFailures'], ['open-data-loc'])
        self.assertEqual(value['feedPaused'][0]['reason'], 'e-Stat appID未登録')

    def test_daytime_urgent_retry_waits_for_normal_turn_but_new_event_is_immediate(self):
        self.setup_target()
        actor = service.get('PERSONAS', self.actor_id)
        event = m.urgent_items(actor, self.feed(), self.now)[0]
        service.transaction(m.reserve(event, self.now))
        later = self.now + timedelta(minutes=31)
        self.assertIsNone(m.pending(service, {'pending':[event]}, [actor], later))
        fresh = {**event, 'eventId':'new-event', 'publishedAt':later.isoformat(), 'detectedAt':later.isoformat()}
        self.assertEqual(m.pending(service, {'pending':[event,fresh]}, [actor], later), fresh)
        self.table.put_item(Item={'pk':'SYSTEM','sk':'NORMAL_ROTATION','updatedAt':(self.now+timedelta(minutes=30)).isoformat()})
        self.assertEqual(m.pending(service, {'pending':[event]}, [actor], later), event)

    def test_scheduled_ash_forecast_is_not_a_new_critical_alert(self):
        actor = {'id':'664650ee-19e6-5c2c-b5d6-b6d54956a677','publicFeedSourceIds':['kagoshima-volcano']}
        feed = self.feed('降灰予報（定時）', excerpt='現在は噴火警戒レベル３です。噴火した場合の予報。')
        feed['sources'][0]['id'] = 'kagoshima-volcano'
        self.assertEqual(m.urgent_items(actor, feed, self.now), [])
        feed['sources'][0]['items'][0]['title'] = '噴火速報'
        self.assertEqual(len(m.urgent_items(actor, feed, self.now)), 1)

    def test_monitor_checks_at_night_and_when_generation_disabled_without_posting(self):
        self.setup_target()
        night=self.now-timedelta(hours=9)
        class Night(datetime):
            @classmethod
            def now(cls,tz=None):return night
        self.table.update_item(Key={'pk':'SYSTEM','sk':'SETTINGS'},UpdateExpression='SET enabled = :no',ExpressionAttributeValues={':no':False})
        with patch.object(service,'datetime',Night),patch.object(service,'call_openai') as generate:
            self.assertEqual(service.worker({'scheduledAt':night.isoformat()},None)['state'],'disabled')
            generate.assert_not_called()
            self.assertEqual(service.get('SYSTEM','MIO_MONITOR')['checkedAt'],night.isoformat())

    def test_urgent_runs_at_night_but_keeps_global_stop_and_retry_backoff(self):
        self.setup_target()
        self.now=self.now-timedelta(hours=9)
        class Night(datetime):
            @classmethod
            def now(cls,tz=None):return self_now
        self_now=self.now
        actor=service.get('PERSONAS',self.actor_id)
        event=m.urgent_items(actor,self.feed(),self.now)[0]
        with patch.object(service,'datetime',Night),patch.object(m,'check',return_value={'pending':[event]}),patch.object(service,'call_openai',return_value=('品川区の公式警報の更新です。',{})) as generate:
            self.assertEqual(service.worker({'scheduledAt':self.now.isoformat()},None)['state'],'posted')
            generate.assert_called_once()
        event2=copy.deepcopy(event);event2['eventId']='another'
        service.transaction(m.reserve(event2,self.now))
        self.assertIsNone(m.pending(service,{'pending':[event2]},[actor],self.now))
        self.assertEqual(m.pending(service,{'pending':[event2]},[actor],self.now+timedelta(minutes=31)),event2)
        service.transaction(m.reserve(event2, self.now + timedelta(minutes=31)))
        self.assertIsNone(m.pending(service, {'pending':[event2]}, [actor], self.now + timedelta(minutes=62)))
        with self.assertRaises(Exception):
            service.transaction(m.reserve(event2, self.now + timedelta(minutes=62)))
        self.table.update_item(Key={'pk':'SYSTEM','sk':'SETTINGS'},UpdateExpression='SET enabled = :no',ExpressionAttributeValues={':no':False})
        with patch.object(service,'datetime',Night),patch.object(m,'check',return_value={'pending':[event2]}),patch.object(service,'call_openai') as generate:
            self.assertEqual(service.worker({'scheduledAt':self.now.isoformat()},None)['state'],'disabled')
            generate.assert_not_called()

    def test_request_check_only_queues_monitor_event(self):
        with patch.dict(service.os.environ,{'WORKSPACE_WORKER_NAME':'test-worker'}),patch('boto3.client') as client:
            client.return_value.invoke.return_value={'StatusCode':202}
            self.assertEqual(self.request('PUT','/v1/monitoring/check',{})[1]['state'],'queued')
            import json
            call=client.return_value.invoke.call_args.kwargs
            self.assertEqual(call['InvocationType'],'Event')
            self.assertEqual(json.loads(call['Payload'])['kind'],'monitor-check')
            self.assertNotIn('body',json.loads(call['Payload']))

    def test_iphone_management_uses_live_counts_and_allows_only_check(self):
        import json, mio_agent
        self.actor_id=mio_agent.ACTOR_ID
        self.prepare()
        code,value=self.app_request('GET','/v1/app/mio/management')
        self.assertEqual(code,200)
        data=json.loads(value['context'])
        self.assertEqual(data['registeredPersonaCount'],1)
        self.assertEqual(data['enabledPersonaCount'],1)
        self.assertEqual(data['followedPersonaCount'],1)
        self.assertTrue(data['countConsistent'])
        self.assertEqual(self.app_request('GET','/v1/app/mio/management',scope='openid')[0],403)
        self.assertEqual(self.request('GET','/v1/app/mio/management',subject='other')[0],403)
        self.assertEqual(self.app_request('PUT','/v1/app/mio/check',{'enabled':False})[0],400)
        with patch.object(m,'request_check',return_value={'state':'queued'}) as request:
            self.assertEqual(self.app_request('PUT','/v1/app/mio/check',{})[1]['state'],'queued')
            request.assert_called_once()
        self.assertEqual(self.app_request('DELETE','/v1/app/mio/management')[0],400)
