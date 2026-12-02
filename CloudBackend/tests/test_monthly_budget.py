import io
import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch, Mock
from moto import mock_aws
import test_backend as fixture
import service
import monthly_budget as budget
import media


@mock_aws
class BudgetTests(unittest.TestCase):
    setUp = fixture.BackendTests.setUp
    tearDown = fixture.BackendTests.tearDown
    request = fixture.BackendTests.request
    app_request = fixture.BackendTests.app_request
    prepare = fixture.BackendTests.prepare
    prepare_artist = fixture.BackendTests.prepare_artist

    def save(self, enabled=True, limit='1.00', revision=0):
        code,value=self.request('PUT','/v1/monthly-budget',{'enabled':enabled,'limitUsd':limit,'warningPercent':80,'revision':revision})
        self.assertEqual(code,200,value)
        return value

    def tracker(self):
        self.table.put_item(Item={'pk':'SYSTEM','sk':'WORKER_LEASE','leaseOwner':'owner','leaseUntil':int(self.now.timestamp())+300})
        return budget.Tracker(service,'owner')

    def result(self, input=1000, output=100):
        return {'status':'completed','usage':{'input_tokens':input,'output_tokens':output,'input_tokens_details':{'cached_tokens':0}}}

    def test_settings_scope_validation_revision_and_no_generation(self):
        self.assertFalse(self.request('GET','/v1/monthly-budget')[1]['configured'])
        self.assertEqual(self.request('GET','/v1/monthly-budget',subject='other')[0],403)
        self.assertEqual(self.app_request('GET','/v1/monthly-budget')[0],403)
        self.save()
        self.assertEqual(self.request('PUT','/v1/monthly-budget',{'enabled':True,'limitUsd':'2.00','warningPercent':80,'revision':0})[0],409)
        for amount in ('NaN','Infinity','-1','0','0.001','100000.01'):
            self.assertEqual(self.request('PUT','/v1/monthly-budget',{'enabled':True,'limitUsd':amount,'warningPercent':80,'revision':1})[0],400)
        for value in (True,49,100,'80'):
            with self.assertRaises(service.Invalid):budget.validate({'enabled':True,'limitUsd':'1.00','warningPercent':value})
        self.assertIsNone(service.get('MONTHLY_SPEND','2026-11')) # GET/PUT are read-only for spend

    def test_warning_boundary_stop_raise_off_and_month_rollover(self):
        self.save(limit='1.00')
        t=self.tracker();t.initialise()
        self.table.update_item(Key={'pk':'MONTHLY_SPEND','sk':'2026-11'},UpdateExpression='SET spentNanoUsd = :v',ExpressionAttributeValues={':v':800000000})
        self.assertTrue(budget.view(service)['warning'])
        self.assertFalse(budget.view(service)['stopped'])
        self.table.update_item(Key={'pk':'MONTHLY_SPEND','sk':'2026-11'},UpdateExpression='SET spentNanoUsd = :v',ExpressionAttributeValues={':v':1000000000})
        self.assertEqual(budget.view(service)['reason'],'monthly_budget_reached')
        call=Mock(return_value=self.result())
        with self.assertRaises(budget.BudgetStopped):t.call('body','gpt-5.6-luna',call)
        call.assert_not_called()
        self.save(limit='2.00',revision=1)
        self.assertFalse(budget.view(service)['stopped'])
        self.save(enabled=False,limit='0.01',revision=2)
        self.assertFalse(budget.view(service)['stopped'])
        self.save(limit='1.00',revision=3)
        with patch.object(budget,'now',return_value=datetime(2026,11,30,15,tzinfo=timezone.utc)):
            view=budget.view(service)
        self.assertEqual(view['month'],'2026-12');self.assertEqual(view['spentNanoUsd'],0)
        self.assertFalse(view['stopped'])

    def test_each_call_is_counted_and_following_call_is_blocked(self):
        self.save(limit='0.01')
        t=self.tracker()
        # The one request that crosses the cap is recorded; subsequent image/search/body requests never run.
        t.call('body','gpt-5.6-luna',lambda:self.result(100000,0))
        self.assertEqual(budget.view(service)['spentNanoUsd'],20000000)
        for kind,model in [('images',media.IMAGE_MODEL),('search','gpt-5.6-luna'),('body','gpt-5.6-luna')]:
            call=Mock()
            with self.assertRaises(budget.BudgetStopped):t.call(kind,model,call)
            call.assert_not_called()
        self.assertFalse(budget.view(service)['pending'])

    def test_search_and_image_charges_and_no_double_settlement(self):
        self.save(limit='10.00')
        t=self.tracker()
        search=self.result();search['tool_usage']={'web_search':{'num_requests':2}}
        t.call('search','gpt-5.6-luna',lambda:search)
        ticket=t.reserve('images',media.IMAGE_MODEL)
        photos=media.ImageBatch([b'x']*3,{'input_tokens':100,'input_tokens_details':{'text_tokens':100,'image_tokens':0},'output_tokens':200,'cached_tokens':0})
        t.settle(ticket,photos)
        amount=budget.view(service)['spentNanoUsd']
        self.assertEqual(amount,26820000)
        with self.assertRaises(Exception):t.settle(ticket,photos)
        self.assertEqual(budget.view(service)['spentNanoUsd'],amount)

    def test_failure_pending_unknown_and_unknown_model_stop_safely(self):
        self.save(limit='1.00')
        t=self.tracker()
        with self.assertRaises(budget.BudgetStopped):t.call('body','unknown-model',Mock())
        with self.assertRaisesRegex(ValueError,'offline'):
            t.call('body','gpt-5.6-luna',lambda:(_ for _ in ()).throw(ValueError('offline')))
        self.assertEqual(budget.view(service)['unknownCalls'],1)
        self.assertEqual(budget.view(service)['reason'],'monthly_budget_unconfirmed')
        self.save(enabled=False,revision=1)
        ticket=t.reserve('body','gpt-5.6-luna')
        # Crash before settlement: another invocation cannot overwrite pending while the cap is ON.
        self.save(revision=2)
        with self.assertRaises(budget.BudgetStopped):t.reserve('body','gpt-5.6-luna')
        self.assertEqual(service.get('MONTHLY_SPEND','2026-11')['pendingId'],ticket['id'])

    def test_atomic_setting_change_and_missing_lease_never_call_api(self):
        self.save()
        t=self.tracker();t.initialise()
        self.table.update_item(Key={'pk':'SYSTEM','sk':'WORKER_LEASE'},UpdateExpression='SET leaseOwner = :o',ExpressionAttributeValues={':o':'someone-else'})
        action=Mock()
        with self.assertRaises(budget.BudgetStopped):t.call('body','gpt-5.6-luna',action)
        action.assert_not_called()
        self.assertFalse(budget.view(service)['pending'])
        t=self.tracker()
        original=service.transaction
        def change(actions):
            self.save(limit='0.01',revision=1)
            return original(actions)
        with patch.object(service,'transaction',side_effect=change):
            with self.assertRaises(budget.BudgetStopped):t.call('body','gpt-5.6-luna',action)
        action.assert_not_called()

    def test_worker_all_generation_kinds_stop_before_job_or_secrets(self):
        self.prepare();self.save(limit='0.01')
        t=self.tracker();t.initialise()
        self.table.update_item(Key={'pk':'MONTHLY_SPEND','sk':'2026-11'},UpdateExpression='SET spentNanoUsd = :v',ExpressionAttributeValues={':v':10000000})
        import uuid
        with patch.object(service,'request_openai') as text,patch.object(media,'generate') as images:
            for kind in ('post','daily-blog','image-test'):
                event={'kind':kind,'scheduledAt':self.now.isoformat(),'requestId':str(uuid.uuid4()),'personaId':self.actor_id}
                self.assertEqual(service.worker(event,None)['state'],'monthly_budget_reached')
        text.assert_not_called();images.assert_not_called()
        self.assertEqual(service.query('JOBS')[0],[])

    def test_response_usage_recorded_even_when_output_is_invalid_or_unsaved(self):
        self.prepare();self.save();t=self.tracker()
        data=self.result();data['status']='incomplete'
        service._generation_budget=t
        try:
            with patch.object(service,'_request_openai_response',return_value=data):
                with self.assertRaisesRegex(service.Invalid,'ai_incomplete'):
                    service.request_openai({'model':'gpt-5.6-luna'})
        finally:service._generation_budget=None
        self.assertEqual(budget.view(service)['spentNanoUsd'],320000)
        self.assertEqual(service.query('POSTS')[0],[])

    def test_seed_once_excludes_already_metered_posts_and_partial_seed_stops(self):
        self.save()
        at=self.now.isoformat(timespec='microseconds')
        for identity,metered in [('old',False),('new',True)]:
            self.table.put_item(Item={'pk':'POSTS','sk':at+'#'+identity,'id':identity,'personaId':'x','createdAt':at,'model':'gpt-5.6-luna','usage':self.result()['usage'],'budgetMetered':metered})
        t=self.tracker();t.initialise()
        self.assertEqual(budget.view(service)['spentNanoUsd'],320000)
        self.assertEqual(t.initialise()['spentNanoUsd'],320000)
        self.table.update_item(Key={'pk':'MONTHLY_SPEND','sk':'2026-11'},UpdateExpression='SET baselineIncomplete = :v',ExpressionAttributeValues={':v':True})
        self.assertEqual(budget.view(service)['reason'],'monthly_budget_incomplete')

    def test_body_crossing_cap_is_saved_but_images_and_next_job_do_not_run(self):
        self.prepare_artist()
        self.table.update_item(Key={'pk':'SYSTEM','sk':'SETTINGS'},UpdateExpression='SET #m = :m',ExpressionAttributeNames={'#m':'model'},ExpressionAttributeValues={':m':'gpt-5.6-luna'})
        self.save(limit='0.01')
        data=self.result(100000,0)
        data['output']=[{'type':'message','content':[{'type':'output_text','text':json.dumps({'body':'月額予算の直前に生成した作品。'})}]}]
        with patch.dict(service.os.environ,{'ALLOWED_MODELS':'gpt-5.6-luna'}),patch.object(service,'_request_openai_response',return_value=data) as calls,patch.object(media,'generate') as images:
            result=service.worker({'scheduledAt':self.now.isoformat()},None)
            self.assertEqual(result['state'],'posted')
            self.assertEqual(service.worker({'scheduledAt':self.now.isoformat()},None)['state'],'monthly_budget_reached')
        calls.assert_called_once();images.assert_not_called()
        post=service.query('POSTS')[0][0]
        self.assertEqual(post['imageState'],'budget_stopped')
        self.assertTrue(post['budgetMetered'])
        self.assertEqual(budget.view(service)['spentNanoUsd'],20000000)
