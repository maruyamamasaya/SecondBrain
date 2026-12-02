import copy
import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from moto import mock_aws
import test_backend as fixture
import service
import weekly_news as w
from domain import Invalid
from template import template

NOW = datetime(2026, 11, 22, 11, tzinfo=timezone.utc)

def items():
    return [dict(id=str(i), title='発表'+str(i), excerpt='公式抜粋', url='https://openai.com/news/'+str(i),
        publishedAt=(NOW-timedelta(days=1)).isoformat(), checkedAt=NOW.isoformat(), source='公式') for i in range(3)]

def response(rows=None):
    rows = rows if rows is not None else [dict(id=str(i), event='event'+str(i), summary='変更点と役立つ場面') for i in range(3)]
    return dict(status='completed', usage={}, output=[dict(type='message', content=[dict(type='output_text', text=json.dumps({'items': rows}))])])

class WeeklyNewsTests(unittest.TestCase):
    def test_exact_three_with_original_urls_and_dates(self):
        result=w.generate(items(), 'test-model', NOW, lambda p:response())
        self.assertEqual(len(result['sources']),3)
        self.assertIn('今週の重要ニュース3本',result['body'])
        for item in items(): self.assertIn(item['url'],result['body'])
        self.assertLessEqual(len(result['body']),4000)

    def test_insufficient_duplicate_and_invented_sources(self):
        with self.assertRaises(Invalid): w.generate(items()[:2], 'mock', NOW, lambda p:self.fail('AI禁止'))
        for rows in ([dict(id='0',event='x',summary='a')]*3,
                     [dict(id=str(i),event='same',summary='a') for i in range(3)],
                     [dict(id=str(i+9),event=str(i),summary='a') for i in range(3)],
                     [dict(id=str(i),event=str(i),summary='') for i in range(3)]):
            with self.assertRaises(Invalid): w.generate(items(),'mock',NOW,lambda p:response(rows))
        self.assertIsNone(w.generate(items(),'mock',NOW,lambda p:response([])))

    def test_cache_filters_dates_hosts_staleness_and_duplicates(self):
        records=items()+[{**items()[0],'id':'duplicate'}, {**items()[0],'url':'https://evil.test/a','title':'危険'},
            {**items()[0],'title':'古い','publishedAt':(NOW-timedelta(days=8)).isoformat()},
            {**items()[0],'title':'未来','publishedAt':(NOW+timedelta(seconds=1)).isoformat()}]
        source=dict(id='openai',name='OpenAI',state='ok',stale=False,hosts=['openai.com'],checkedAt=NOW.isoformat(),items=records)
        with patch.object(w.public_feeds,'snapshot',return_value=dict(enabled=True,sources=[source])):
            self.assertEqual(len(w.candidates(None,NOW,NOW)),3)
            source['stale']=True
            self.assertEqual(w.candidates(None,NOW,NOW),[])

    def test_schedule_sunday_twenty_jst_with_no_retry(self):
        schedule=template()['Resources']['WeeklyNewsSchedule']['Properties']
        self.assertEqual(schedule['ScheduleExpression'],'cron(0 20 ? * SUN *)')
        self.assertEqual(schedule['ScheduleExpressionTimezone'],'Asia/Tokyo')
        self.assertEqual(schedule['Target']['RetryPolicy']['MaximumRetryAttempts'],0)

@mock_aws
class WeeklyNewsWorkerTests(unittest.TestCase):
    setUp=fixture.BackendTests.setUp
    tearDown=fixture.BackendTests.tearDown
    request=fixture.BackendTests.request
    app_request=fixture.BackendTests.app_request
    prepare=fixture.BackendTests.prepare

    def ready(self):
        self.prepare()
        actor=service.get('PERSONAS',self.actor_id)
        actor.update(pk='PERSONAS',sk=w.ACTOR_ID,id=w.ACTOR_ID)
        self.table.put_item(Item=actor)
        self.table.put_item(Item=dict(pk='PERSONA_FOLLOWS',sk=w.ACTOR_ID,following=True))
        return service.get('SYSTEM','SETTINGS')

    def test_once_per_week_existing_daily_cap_and_release(self):
        config=self.ready()
        with patch.object(w,'candidates',return_value=items()), patch.object(service,'_request_openai_response',return_value=response()) as ai:
            self.assertEqual(w.run(service,config,NOW,NOW)['state'],'posted')
            self.assertEqual(w.run(service,config,NOW,NOW)['state'],'duplicate_or_limit')
            self.assertEqual(ai.call_count,1)
        post=service.catalog('POSTS')[0]
        self.assertEqual(len(post['sources']),3)
        self.assertTrue(post['budgetMetered'])
        self.assertEqual(service.get('DAILY','2026-11-22')['attempts'],1)
        self.assertEqual(service.get('SYSTEM','WORKER_LEASE')['leaseUntil'],0)

    def test_off_schedule_unfollowed_and_missing_sources_do_not_generate(self):
        config=self.ready()
        with patch.object(service,'_request_openai_response',side_effect=AssertionError('AI禁止')):
            self.assertEqual(w.run(service,config,NOW-timedelta(days=1),NOW)['state'],'not_due')
            with patch.object(w,'candidates',return_value=[]):
                self.assertEqual(w.run(service,config,NOW,NOW)['state'],'weekly_no_sources')
            self.table.put_item(Item=dict(pk='PERSONA_FOLLOWS',sk=w.ACTOR_ID,following=False))
            self.assertEqual(w.run(service,config,NOW,NOW)['state'],'no_persona')
        self.assertEqual(service.catalog('POSTS'),[])

    def test_normal_and_blog_ticks_yield_to_weekly_lease(self):
        self.ready()
        with patch.object(service,'datetime') as clock,patch.object(service,'_request_openai_response') as ai:
            clock.now.return_value=NOW
            clock.fromisoformat.side_effect=datetime.fromisoformat
            for kind in (None,'daily-blog'):
                self.assertEqual(service.worker(dict(kind=kind,scheduledAt=NOW.isoformat()),None)['state'],'weekly_slot')
            ai.assert_not_called()

    def test_worker_dispatch_and_global_stop(self):
        self.ready()
        event=dict(kind='weekly-news',scheduledAt=self.now.isoformat())
        with patch.object(w,'run',return_value={'state':'not_due'}) as weekly:
            self.assertEqual(service.worker(event,None)['state'],'not_due')
            weekly.assert_called_once()
        settings=service.get('SYSTEM','SETTINGS')
        self.table.put_item(Item={**settings,'enabled':False})
        with patch.object(w,'run') as weekly:
            self.assertEqual(service.worker(event,None)['state'],'disabled')
            weekly.assert_not_called()

    def test_unfollow_during_generation_prevents_publication(self):
        config=self.ready()
        def unfollow(payload):
            self.table.put_item(Item=dict(pk='PERSONA_FOLLOWS',sk=w.ACTOR_ID,following=False))
            return response()
        with patch.object(w,'candidates',return_value=items()),patch.object(service,'_request_openai_response',side_effect=unfollow):
            self.assertEqual(w.run(service,config,NOW,NOW)['state'],'failed')
        self.assertEqual(service.catalog('POSTS'),[])

    def test_budget_stop_prevents_paid_call(self):
        config=self.ready()
        with patch.object(w,'candidates',return_value=items()), patch.object(w.monthly_budget.Tracker,'call',side_effect=w.monthly_budget.BudgetStopped('monthly_budget_reached')), patch.object(service,'_request_openai_response') as ai:
            self.assertEqual(w.run(service,config,NOW,NOW)['state'],'budget_stopped')
            ai.assert_not_called()
        self.assertEqual(service.catalog('POSTS'),[])

    def test_daily_limit_and_generation_failure_do_not_publish(self):
        config=self.ready()
        self.table.put_item(Item=dict(pk='DAILY',sk='2026-11-22',attempts=config['dailyLimit']))
        with patch.object(w,'candidates',return_value=items()),patch.object(service,'_request_openai_response') as ai:
            self.assertEqual(w.run(service,config,NOW,NOW)['state'],'duplicate_or_limit')
            ai.assert_not_called()
        self.table.delete_item(Key=dict(pk='DAILY',sk='2026-11-22'))
        with patch.object(w,'candidates',return_value=items()),patch.object(service,'_request_openai_response',side_effect=Invalid('失敗')):
            self.assertEqual(w.run(service,config,NOW,NOW)['state'],'failed')
        self.assertEqual(service.catalog('POSTS'),[])
        self.assertEqual(service.get('SYSTEM','WORKER_LEASE')['leaseUntil'],0)
