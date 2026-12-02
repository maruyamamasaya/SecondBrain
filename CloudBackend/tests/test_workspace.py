import json
import uuid
import unittest
from unittest.mock import patch
from moto import mock_aws
import test_backend as backend_fixture
import service
import workspace


@mock_aws
class WorkspaceTests(unittest.TestCase):
    setUp = backend_fixture.BackendTests.setUp
    tearDown = backend_fixture.BackendTests.tearDown
    request = backend_fixture.BackendTests.request
    app_request = backend_fixture.BackendTests.app_request

    def actor(self):
        self.table.put_item(Item={'pk':'PERSONAS','sk':self.actor_id,'id':self.actor_id,'name':'凪','instructions':'落ち着いた口調','enabled':True})
        self.table.put_item(Item={'pk':'SYSTEM','sk':'SETTINGS','enabled':False,'model':'test-model','dailyLimit':200,'revision':1})

    def send(self, body='Webからの投稿', **extra):
        value = {'id':str(uuid.uuid4()),'body':body,**extra}
        with patch.object(workspace, 'dispatch', return_value=True):
            code, result = self.request('POST','/v1/workspace/posts',value)
        self.assertEqual(code,200,result)
        return value,result

    def run_reply(self, identity):
        response = {'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'一緒に考えましょう。'}]}],
                    'usage':{'input_tokens':10,'output_tokens':10}}
        with patch.object(service,'request_openai',return_value=response) as generated:
            result = service.worker({'kind':'workspace-reply','messageId':identity},None)
        return result,generated

    def test_post_replay_collision_auth_and_legacy_feed_isolation(self):
        value,result = self.send()
        code,replay=self.request('POST','/v1/workspace/posts',value)
        self.assertEqual(code,200);self.assertEqual(result,replay)
        self.assertEqual(self.request('POST','/v1/workspace/posts',{**value,'body':'違う'})[0],400)
        self.assertEqual(self.request('GET','/v1/workspace/posts',subject='other')[0],403)
        self.assertEqual(self.app_request('POST','/v1/app/workspace/posts',value)[0],403)
        code,feed=self.app_request('GET','/v1/app/workspace/posts',after='0')
        self.assertEqual(code,200);self.assertEqual(len(feed['items']),1)
        self.assertEqual(feed['items'][0]['role'],'human')
        self.assertNotIn('fingerprint',feed['items'][0])
        self.assertEqual(self.app_request('GET','/v1/app/posts')[1]['items'],[])
        self.assertEqual(self.request('GET','/v1/posts')[1]['items'],[])

    def test_reply_and_followup_use_one_persona_and_only_this_thread(self):
        self.actor()
        _,root=self.send(personaId=self.actor_id)
        first_id=root['post']['id']
        first,called=self.run_reply(first_id)
        self.assertEqual(first['state'],'completed');self.assertEqual(called.call_count,1)
        self.assertEqual(self.run_reply(first_id)[1].call_count,0)
        data=self.request('GET','/v1/workspace/threads/'+first_id)[1]
        self.assertEqual([p['role'] for p in data['items']],['human','ai'])
        self.assertFalse(data['pending'])
        self.send('別の会話には秘密の単語')
        value,follow=self.send('続けて教えて',parentId=data['lastId'],personaId=self.actor_id)
        _,called=self.run_reply(value['id'])
        prompt=called.call_args.args[0]
        self.assertEqual(len(prompt['input']),3)
        self.assertNotIn('秘密の単語',json.dumps(prompt,ensure_ascii=False))
        self.assertFalse(prompt['store']);self.assertEqual(follow['post']['threadId'],first_id)
        self.assertEqual(self.request('POST','/v1/workspace/posts',{'id':str(uuid.uuid4()),'body':'誤った相手','parentId':data['lastId'],'personaId':str(uuid.uuid4())})[0],400)

    def test_failure_and_busy_preserve_human_and_never_regenerate_on_replay(self):
        self.actor();value,root=self.send(personaId=self.actor_id)
        with patch.object(service,'request_openai',side_effect=RuntimeError('secret external response')):
            result=service.worker({'kind':'workspace-reply','messageId':value['id']},None)
        self.assertEqual(result['state'],'failed')
        self.assertIsNotNone(workspace.post(service,value['id']))
        self.assertFalse(self.request('GET','/v1/workspace/threads/'+value['id'])[1]['pending'])
        _,replay=self.request('POST','/v1/workspace/posts',value)
        self.assertEqual(replay['job']['state'],'failed')
        self.assertNotIn('secret',json.dumps(replay))
        self.assertEqual(self.run_reply(value['id'])[1].call_count,0)
        value,_=self.send(personaId=self.actor_id)
        self.table.put_item(Item={'pk':'SYSTEM','sk':'WORKER_LEASE','leaseOwner':'other','leaseUntil':int(self.now.timestamp())+300})
        result,called=self.run_reply(value['id'])
        self.assertEqual(result['state'],'busy_or_expired');called.assert_not_called()
        self.assertEqual(service.get('SYSTEM','WORKER_LEASE')['leaseOwner'],'other')

    def test_validation_pending_and_sequence_pages(self):
        self.actor()
        for body in ['', '  ', 'あ'*141]:
            self.assertEqual(self.request('POST','/v1/workspace/posts',{'id':str(uuid.uuid4()),'body':body})[0],400)
        self.assertEqual(self.request('POST','/v1/workspace/posts',{'id':str(uuid.uuid4()),'body':'本文','parentId':str(uuid.uuid4())})[0],400)
        value,_=self.send(personaId=self.actor_id)
        self.assertEqual(self.request('POST','/v1/workspace/posts',{'id':str(uuid.uuid4()),'body':'返信待ち','parentId':value['id'],'personaId':self.actor_id})[0],400)
        for i in range(3):self.send(str(i))
        asc=workspace.query(service,'WORKSPACE_POSTS',after='0',limit=2)
        self.assertEqual([p['sequence'] for p in asc['items']],['00000000000000000001','00000000000000000002'])
        next_page=workspace.query(service,'WORKSPACE_POSTS',after=asc['after'])
        self.assertEqual(len(next_page['items']),2)
        desc=workspace.query(service,'WORKSPACE_POSTS',limit=2)
        self.assertEqual(desc['items'][0]['sequence'],'00000000000000000004')
        self.assertEqual(len(workspace.query(service,'WORKSPACE_POSTS',before=desc['before'])['items']),2)
        self.assertEqual(self.app_request('GET','/v1/app/workspace/posts',after='invalid')[0],400)

    def test_budget_stops_before_paid_request(self):
        self.actor();value,_=self.send(personaId=self.actor_id)
        with patch.object(service.monthly_budget.Tracker,'check',side_effect=service.monthly_budget.BudgetStopped('monthly_budget_reached')):
            result,called=self.run_reply(value['id'])
        called.assert_not_called();self.assertEqual(result['state'],'failed')
        self.assertEqual(workspace.job_view(service,value['id'])['error'],'budget_stopped')

    def test_manual_daily_limit_stops_before_generation_without_consuming_lease(self):
        self.actor(); value,_=self.send(personaId=self.actor_id)
        self.table.put_item(Item={'pk':'WORKSPACE_DAILY','sk':'2026-11-19','attempts':200})
        result,called=self.run_reply(value['id'])
        called.assert_not_called();self.assertEqual(result['state'],'daily_limit')
        self.assertIsNone(service.get('SYSTEM','WORKER_LEASE'))
        self.assertFalse(self.request('GET','/v1/workspace/threads/'+value['id'])[1]['pending'])

    def test_dispatch_failure_keeps_queued_post_and_replay_redispatches_same_job(self):
        self.actor(); value,_=self.send(personaId=self.actor_id)
        with patch.object(workspace,'dispatch',return_value=False) as dispatched:
            code,result=self.request('POST','/v1/workspace/posts',value)
        self.assertEqual(code,200);self.assertEqual(result['job']['state'],'queued')
        dispatched.assert_called_once_with(service,value['id'])
        self.assertEqual(len(workspace.query(service,'WORKSPACE_POSTS')['items']),1)

    def test_gateway_scopes_and_key_read_stays_worker_only(self):
        from template import template
        resources=template()['Resources']
        self.assertEqual(resources['AppWorkspacePosts']['Properties']['AuthorizationScopes'],['secondbrain/app'])
        self.assertNotIn('secretsmanager:GetSecretValue',json.dumps(resources['ApiFunctionRole']))
        self.assertIn('lambda:InvokeFunction',json.dumps(resources['ApiFunctionRole']))

    def live_actor(self):
        self.actor()
        self.table.update_item(Key={'pk':'PERSONAS','sk':self.actor_id},UpdateExpression='SET #a=:a, externalSearchEnabled=:on, externalSearchTopics=:t, externalSearchDomains=:d',ExpressionAttributeNames={'#a':'archive'},ExpressionAttributeValues={':a':json.dumps({'configuration':{'liveInformationSearch':True}}),':on':True,':t':'今日の音楽番組',':d':['tbs.co.jp','tv-asahi.co.jp']})

    def test_live_information_reply_forces_fresh_search_and_keeps_verified_source(self):
        self.live_actor();value,_=self.send('今日の音楽番組は？',personaId=self.actor_id)
        response={'status':'completed','output':[{'type':'web_search_call','status':'completed'},{'type':'message','content':[{'type':'output_text','text':'番組表で確認した内容です。','annotations':[{'type':'url_citation','url':'https://www.tbs.co.jp/cdtv_livelive/','title':'公式番組'}]}]}],'usage':{'input_tokens':10,'output_tokens':10}}
        with patch.object(service,'request_openai',return_value=response) as called:
            result=service.worker({'kind':'workspace-reply','messageId':value['id']},None)
        self.assertEqual(result['state'],'completed')
        payload=called.call_args.args[0]
        self.assertEqual(payload['tool_choice'],{'type':'web_search'})
        self.assertEqual(payload['max_tool_calls'],1)
        self.assertEqual(payload['tools'][0]['filters']['allowed_domains'],['tbs.co.jp','tv-asahi.co.jp'])
        self.assertIn('2026-11-19 12:00',payload['instructions'])
        replies=[p for p in workspace.query(service,'WORKSPACE_POSTS')['items'] if p['role']=='ai']
        self.assertIn('https://www.tbs.co.jp/cdtv_livelive/',replies[0]['body'])

    def test_live_information_never_publishes_unsourced_current_claims(self):
        self.live_actor();value,_=self.send('今日の番組は？',personaId=self.actor_id)
        result,called=self.run_reply(value['id'])
        self.assertEqual(result['state'],'failed')
        self.assertEqual(len(workspace.query(service,'WORKSPACE_POSTS')['items']),1)

    def test_live_information_search_off_stops_before_paid_call(self):
        self.live_actor()
        self.table.update_item(Key={'pk':'PERSONAS','sk':self.actor_id},UpdateExpression='SET externalSearchEnabled=:off',ExpressionAttributeValues={':off':False})
        value,_=self.send(personaId=self.actor_id)
        result,called=self.run_reply(value['id'])
        self.assertEqual(result['state'],'failed');called.assert_not_called()

    def test_art_live_search_uses_field_neutral_instructions_and_museum_citations(self):
        self.live_actor()
        actor=self.table.get_item(Key={'pk':'PERSONAS','sk':self.actor_id})['Item']
        actor.update(instructions='美術館の公式情報で展覧会と絵画を調べる。', externalSearchDomains=['nmwa.go.jp'])
        self.table.put_item(Item=actor)
        value,_=self.send('昔の画家の展覧会はありますか？',personaId=self.actor_id)
        response={'output':[{'type':'web_search_call','status':'completed'},
            {'type':'message','content':[{'type':'output_text','text':'公式の展覧会情報で確認しました。',
             'annotations':[{'type':'url_citation','url':'https://www.nmwa.go.jp/jp/exhibitions/','title':'展覧会'}]}]}]}
        with patch.object(service,'request_openai',return_value=response) as called:
            result=service.worker({'kind':'workspace-reply','messageId':value['id']},None)
        self.assertEqual(result['state'],'completed')
        payload=called.call_args.args[0]
        self.assertIn('所蔵と展示中',payload['instructions'])
        self.assertIn('開催中と開催予定',payload['instructions'])
        self.assertNotIn('放送局',payload['instructions'])
        self.assertNotIn('放送予定',payload['instructions'])
        self.assertEqual(payload['tools'][0]['filters']['allowed_domains'],['nmwa.go.jp'])

    def test_mio_runs_a_real_tool_roundtrip_and_saves_one_reply(self):
        import mio_agent
        self.actor_id=mio_agent.ACTOR_ID
        self.actor()
        current=self.table.get_item(Key={'pk':'PERSONAS','sk':self.actor_id})['Item']
        self.table.put_item(Item={**current,'name':'ミオ'})
        value,_=self.send(body='全体の状況を確認して',personaId=self.actor_id)
        responses=[{'output':[{'type':'function_call','name':'workspace_overview','arguments':'{}','call_id':'status'}], 'usage':{'input_tokens':10}},
                   {'output':[{'type':'message','content':[{'type':'output_text','text':'担当一覧と生成状態を確認しました。'}]}], 'usage':{'input_tokens':20}}]
        with patch.object(service,'request_openai',side_effect=responses) as called:
            result=service.worker({'kind':'workspace-reply','messageId':value['id']},None)
        self.assertEqual(result['state'],'completed')
        self.assertEqual(called.call_count,2)
        result=self.request('GET','/v1/workspace/threads/'+value['id'])[1]
        self.assertEqual(len(result['items']),2)
        self.assertIn('確認しました',result['items'][-1]['body'])
        stored=self.table.get_item(Key={'pk':'WORKSPACE_POST','sk':result['items'][-1]['id']})['Item']
        self.assertEqual(stored['usage']['input_tokens'],30)
