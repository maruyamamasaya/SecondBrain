import copy,json,sys,unittest,uuid
from pathlib import Path
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import service,domain_workflow as w,persona_roles as roles,mio_agent
import test_backend as backend
from moto import mock_aws

@mock_aws
class WorkflowTests(unittest.TestCase):
    setUp=backend.BackendTests.setUp
    tearDown=backend.BackendTests.tearDown
    request=backend.BackendTests.request
    app_request=backend.BackendTests.app_request
    prepare=backend.BackendTests.prepare

    def target(self,name='アニメ制作ノートのあや'):
        role=next(r for r in roles.ROLES if r['name']==name)
        self.actor_id=role['id'];self.prepare()
        self.table.put_item(Item={'pk':'SYSTEM','sk':'DOMAIN_ROLE_PLAN','version':'test'})
        return role

    def value(self,role,**extra):
        return {'domain':role['domain'],'personaId':role['id'],'topicKey':'https://example.com/release?utm_source=x',
            'title':'公式制作資料を読む','purpose':role['primary'],'instruction':'新しい公式資料を確認し、制作上の違いがある場合だけ解説。根拠不足なら要相談。',
            'priority':'normal','publicQuery':'','referenceURLs':['https://example.com/release'],'newContribution':'',**extra}

    def execute(self,value):return w.issue(service,value)

    def test_registry_matches_approved_26_and_eight_domains(self):
        self.assertEqual(len(roles.APPROVED_IDS),26)
        self.assertEqual(len(roles.DOMAINS),8)
        self.assertEqual(sum(r['primary']=='速報' for r in roles.APPROVED_ROLES),7)
        self.assertEqual(sum(r['primary']=='一次確認' for r in roles.APPROVED_ROLES),10)
        self.assertEqual(sum(r['primary']=='考察' for r in roles.APPROVED_ROLES),8)

    def test_issue_replay_revision_cancellation_and_audit(self):
        role=self.target();value=self.value(role)
        first=self.execute(value);task=first['task'];self.assertEqual(task['state'],'queued')
        self.assertTrue(self.execute(value)['replayed'])
        self.assertEqual(len(w.active(service)),1)
        with self.assertRaises(service.Invalid):self.execute({**value,'instruction':'別の内容'})
        revised=w.revise(service,role['domain'],task['id'],{'revision':1,'instruction':'追加の比較点を確認'})['task']
        self.assertEqual(revised['revision'],2)
        with self.assertRaises(service.Invalid):w.revise(service,role['domain'],task['id'],{'revision':1,'cancel':True})
        cancelled=w.revise(service,role['domain'],task['id'],{'revision':2,'cancel':True})['task']
        self.assertEqual(cancelled['state'],'cancelled');self.assertEqual(w.active(service),[])
        history=service.query('DOMAIN_AUDIT#'+task['id'])[0]
        self.assertEqual([h['instruction'] for h in history], [value['instruction'],'追加の比較点を確認','追加の比較点を確認'])
        self.assertEqual(int(service.get('SYSTEM','DOMAIN_COUNT#'+role['domain'])['active']),0)

    def test_domain_scope_validation_and_single_global_breaking_owner(self):
        role=self.target('アニメ新作便のつむぎ')
        task=self.execute(self.value(role))['task']
        other=next(r for r in roles.ROLES if r['name']=='VTuber通信のすい')
        self.table.put_item(Item={**service.get('PERSONAS',self.actor_id),'id':other['id'],'sk':other['id']})
        with self.assertRaises(service.Invalid):self.execute(self.value(other))
        with self.assertRaises(service.Invalid):self.execute(self.value(role,domain='living'))
        with self.assertRaises(service.Invalid):self.execute(self.value(role,purpose='考察'))
        with self.assertRaises(service.Invalid):self.execute(self.value(role,deadline=(self.now-timedelta(seconds=1)).isoformat()))
        self.assertEqual(len(w.active(service)),1)
        self.assertEqual(task['state'],'queued')

    def raw_decision(self,decision='post',body='公式資料では、作画と美術の組み合わせが変わったことが示されています。',reason='取得済みの公式資料に制作上の違いがある',ids=None):
        return {'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':json.dumps({'decision':decision,'body':body,'reason':reason,'evidenceIds':['source'] if ids is None else ids},ensure_ascii=False)}]}],'usage':{'input_tokens':10,'output_tokens':20,'total_tokens':30}}

    def run_task(self,task,response=None,side_effect=None):
        actor=service.get('PERSONAS',task['personaId']);config=service.get('SYSTEM','SETTINGS')
        source={'id':'source','sha256':'content','title':'公式制作資料','url':'https://example.com/release','excerpt':'制作に関する公式資料'}
        with patch.object(service.public_feeds,'references',return_value=[source]),patch.object(service,'request_openai',return_value=response or self.raw_decision(),side_effect=side_effect) as api:
            result=w.run_task(service,actor,config,self.now,w.get_task(service,task['domain'],task['id']))
        return result,api

    def test_task_reads_instruction_decides_and_commits_post_result_atomically(self):
        role=self.target();task=self.execute(self.value(role))['task']
        result,api=self.run_task(task)
        self.assertEqual(result['state'],'posted')
        self.assertIn(task['instruction'],api.call_args.args[0]['input'])
        stored=w.get_task(service,role['domain'],task['id']);self.assertEqual(stored['state'],'posted')
        results=service.query('DOMAIN_RESULTS#'+task['id'])[0]
        self.assertEqual(results[0]['postId'],result['postId'])
        self.assertEqual(service.query('POSTS')[0][0]['id'],result['postId'])
        self.assertEqual(w.active(service),[])
        self.assertTrue(service.query('DOMAIN_REPORT_PENDING')[0])

    def test_public_query_searches_even_when_feed_has_sources(self):
        import source_exploration
        role=self.target();task=self.execute(self.value(role,publicQuery='アニメ 制作資料'))['task']
        with patch.object(source_exploration,'search',return_value={'sources':[]}) as explore, patch.object(service,'search_specialty',return_value=([],{})) as search:
            result,_=self.run_task(task)
        self.assertEqual(result['state'],'posted')
        explore.assert_called_once_with(service,'ndl','アニメ 制作資料')
        self.assertEqual(search.call_args.args[0]['externalSearchTopics'],'アニメ 制作資料')

    def test_skip_and_needs_review_have_reasons_without_post(self):
        role=self.target()
        for i,choice in enumerate(['skip','needs_review']):
            task=self.execute(self.value(role,topicKey='topic'+str(i)))['task']
            # 同じ枠は実行しないため別slotへ。
            when=self.now+timedelta(minutes=5*i)
            with patch.object(service,'plan',side_effect=lambda at,limit:('2026-11-19','slot-'+str(i),100)):
                result,_=self.run_task(task,self.raw_decision(choice,'','根拠不足で見送り',[]))
            self.assertEqual(result['state'],'skipped' if choice=='skip' else 'needs_review')
        self.assertEqual(service.query('POSTS')[0],[])
        self.assertEqual(w.active(service),[])

    def test_cancel_during_generation_prevents_publication_and_preserves_cancel(self):
        role=self.target();task=self.execute(self.value(role))['task']
        def cancel(payload):
            w.revise(service,role['domain'],task['id'],{'revision':1,'cancel':True})
            return self.raw_decision()
        result,_=self.run_task(task,side_effect=cancel)
        self.assertEqual(result['state'],'cancelled')
        self.assertEqual(service.query('POSTS')[0],[])
        self.assertEqual(w.get_task(service,role['domain'],task['id'])['state'],'cancelled')
        self.assertEqual(int(service.get('SYSTEM','DOMAIN_COUNT#'+role['domain'])['active']),0)

    def test_unfollow_during_generation_prevents_post_and_retries_later(self):
        role=self.target();task=self.execute(self.value(role))['task']
        def unfollow(payload):
            self.table.put_item(Item={'pk':'PERSONA_FOLLOWS','sk':role['id'],'following':False})
            return self.raw_decision()
        result,_=self.run_task(task,side_effect=unfollow)
        self.assertEqual(result['state'],'deferred')
        self.assertEqual(service.query('POSTS')[0],[])
        self.assertEqual(w.active(service)[0]['state'],'deferred')

    def test_failure_is_not_success_and_abandoned_lease_needs_review(self):
        role=self.target();task=self.execute(self.value(role))['task']
        result,_=self.run_task(task,side_effect=RuntimeError('no provider'))
        self.assertEqual(result['state'],'deferred')
        self.assertEqual(service.query('POSTS')[0],[])
        current=w.get_task(service,role['domain'],task['id']);current.update(state='running',leaseUntil=0,leaseOwner='dead')
        self.table.put_item(Item=current);self.table.put_item(Item={'pk':'DOMAIN_ACTIVE#'+role['domain'],'sk':task['id'],**w.pointer(current)})
        w.reconcile(service)
        self.assertEqual(w.get_task(service,role['domain'],task['id'])['state'],'needs_review')
        self.assertEqual(w.active(service),[])

    def test_untrusted_evidence_rejected(self):
        role=self.target();task=self.execute(self.value(role))['task']
        result,_=self.run_task(task,self.raw_decision(ids=['invented']))
        self.assertEqual(result['state'],'deferred');self.assertFalse(service.query('POSTS')[0])

    def test_hourly_ai_analysis_report_once_per_hour_even_with_no_changes(self):
        self.target('ミオ')
        response={'output':[{'type':'message','content':[{'type':'output_text','text':json.dumps({'body':'【ミオの定例報告】登録AIは1人です。大きな変化はありません。','skipReason':''},ensure_ascii=False)}]}],'usage':{'input_tokens':10,'output_tokens':10}}
        with patch.object(mio_agent,'respond',return_value=response) as ai:
            first=service.worker({'scheduledAt':self.now.isoformat()},None)
            second=service.worker({'scheduledAt':self.now.isoformat()},None)
        self.assertTrue(first['report']);self.assertTrue(first['hourly'])
        self.assertEqual(service.get('SYSTEM','MIO_MONITOR')['checkedAt'],self.now.isoformat())
        self.assertEqual(first['analysisState'],'completed');self.assertEqual(ai.call_count,1)
        self.assertEqual(len(service.query('POSTS')[0]),1)
        self.assertTrue(service.get('DOMAIN_HOURLY_REPORT','2026-11-19T12'))

    def test_api_owner_scope_and_rpc_idempotency(self):
        role=self.target();value=self.value(role)
        self.assertEqual(self.request('POST','/v1/domains/anime/instructions',value,subject='other')[0],403)
        self.assertEqual(self.app_request('POST','/v1/domains/anime/instructions',value)[0],403)
        self.assertEqual(self.request('POST','/v1/domains/anime/instructions',value)[0],200)
        mio=next(r for r in roles.ROLES if r['name']=='ミオ')
        self.table.put_item(Item={**service.get('PERSONAS',role['id']),'id':mio['id'],'sk':mio['id'],'name':'ミオ'})
        call={'name':'get_domain_instruction','arguments':{'domain':'anime','id':self.execute(value)['task']['id']},'requestId':str(uuid.uuid4())}
        code,first=self.app_request('POST','/v1/app/mio/tools',call)
        self.assertEqual(code,200);self.assertEqual(first['task']['state'],'queued')
        self.assertEqual(self.app_request('POST','/v1/app/mio/tools',call)[1],first)
        self.assertEqual(self.app_request('POST','/v1/app/mio/tools',{**call,'name':'delete_persona'})[0],400)
        self.assertEqual(self.app_request('GET','/v1/app/mio/tools',scope='openid')[0],403)

    def test_publication_shares_url_and_angle_but_allows_verified_feed_update(self):
        role=self.target();actor=service.get('PERSONAS',role['id'])
        source={'id':'a','url':'https://example.com/release?utm_source=tracker','sha256':'v1','kind':'publicFeed'}
        service.transaction(roles.publication_actions(service,actor,[source],'post'))
        self.assertEqual(roles.fresh_sources(service,actor,[source]),[])
        self.assertEqual(roles.fresh_sources(service,actor,[{**source,'sha256':'v2'}]),[{**source,'sha256':'v2'}])
        video_actor={**actor,'externalSearchMode':'youtube'}
        self.assertEqual(roles.fresh_sources(service,video_actor,[{**source,'sha256':'v2'}]),[])

    def test_hourly_report_at_night_and_budget_fallback_do_not_fake_analysis(self):
        self.target('ミオ')
        night=self.now-timedelta(hours=9)
        class Clock(datetime):
            @classmethod
            def now(cls,tz=None):return night
        with patch.object(service,'datetime',Clock),patch.object(mio_agent,'respond',side_effect=service.monthly_budget.BudgetStopped('limit')):
            result=service.worker({'scheduledAt':night.isoformat()},None)
        self.assertEqual(result['state'],'posted');self.assertEqual(result['analysisState'],'budget_stopped')
        post=service.query('POSTS')[0][0]
        self.assertEqual(post['model'],'system');self.assertIn('分析は予算停止',post['body'])

    def test_hourly_respects_global_stop_and_200_attempt_limit(self):
        self.target('ミオ')
        day,_,_=service.plan(self.now,200)
        self.table.put_item(Item={'pk':'DAILY','sk':day,'attempts':200})
        with patch.object(mio_agent,'respond') as ai:
            result=service.worker({'scheduledAt':self.now.isoformat()},None)
        self.assertEqual(result['state'],'duplicate_or_limit');ai.assert_not_called()
        self.assertFalse(service.query('POSTS')[0])
        self.table.update_item(Key={'pk':'SYSTEM','sk':'SETTINGS'},UpdateExpression='SET enabled = :no',ExpressionAttributeValues={':no':False})
        with patch.object(mio_agent,'respond') as ai:
            self.assertEqual(service.worker({'scheduledAt':self.now.isoformat()},None)['state'],'disabled')
        ai.assert_not_called()

    def test_deadline_expiring_during_decision_never_publishes(self):
        role=self.target();task=self.execute(self.value(role,deadline=(self.now+timedelta(minutes=1)).isoformat()))['task']
        later=self.now+timedelta(minutes=2)
        class Late(datetime):
            @classmethod
            def now(cls,tz=None):return later
        def expire(payload):
            self.clock.stop();self.clock=patch.object(service,'datetime',Late);self.clock.start()
            return self.raw_decision()
        result,_=self.run_task(task,side_effect=expire)
        self.assertEqual(result['state'],'expired');self.assertFalse(service.query('POSTS')[0])

    def test_normal_result_is_recorded_once_with_actual_subject_for_mio(self):
        self.target('アニメ新作便のつむぎ')
        event={'scheduledAt':self.now.isoformat()}
        with patch.object(service,'call_openai',return_value=('新作アニメの公式発表です。公開日が確定しました。',{})):
            result=service.worker(event,None)
        self.assertEqual(result['state'],'posted')
        rows=service.query('DOMAIN_ACTIVITY#anime')[0]
        self.assertEqual(len(rows),1);self.assertIn('公開日が確定',rows[0]['bodyExcerpt'])
        w.note_regular(service,event,result)
        self.assertEqual(len(service.query('DOMAIN_ACTIVITY#anime')[0]),1)

    def test_list_cursor_cannot_escape_domain(self):
        import base64
        self.target()
        value=base64.urlsafe_b64encode(json.dumps({'pk':'PERSONAS','sk':self.actor_id}).encode()).decode()
        event={'queryStringParameters':{'cursor':value}}
        with self.assertRaises(service.Invalid):w.route(service,'GET','/v1/domains/anime/instructions',event)

    def migration_actors(self):
        self.target()
        original=service.get('PERSONAS',self.actor_id)
        actors=[]
        for r in roles.APPROVED_ROLES:
            a={**original,'id':r['id'],'sk':r['id'],'name':r['name'],
                'archive':json.dumps({'configuration':{'role':'旧役割','instructions':'旧指示','updatedAt':1,'characterParameters':{'tone':'やさしい'}},
                                      'persona':{'id':r['id'],'displayName':r['name'],'createdAt':1,'updatedAt':1},'automaticNewsTopics':'旧関心'}),
                'icon':{'key':'unchanged/icon'},'documentIds':['allowed'],'headerTemplateId':'stars'}
            self.table.put_item(Item=a);actors.append(a)
        self.table.put_item(Item={'pk':'SYSTEM','sk':'PERSONA_COUNT','personaCount':26})
        return actors

    def test_role_migration_updates_all_26_and_preserves_assets_and_permissions(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import apply_persona_role_plan as migration
        actors=self.migration_actors()
        self.table.delete_item(Key={'pk':'SYSTEM','sk':'DOMAIN_ROLE_PLAN'})
        updated,actions=migration.operations(actors,self.now)
        service.transaction(actions)
        self.assertEqual(len(service.catalog('PERSONAS')),26)
        for old,new in zip(actors,updated):
            stored=service.get('PERSONAS',old['id'])
            self.assertEqual(stored,new)
            self.assertEqual(stored['icon'],old['icon']);self.assertEqual(stored['documentIds'],['allowed'])
            self.assertEqual(json.loads(stored['archive'])['configuration']['characterParameters'],{'tone':'やさしい'})
            self.assertIn('【分野別の役割】',stored['instructions'])
            self.assertFalse(stored['generateImages'])
        self.assertEqual(len(service.catalog('DOMAIN_POLICY')),8)
        self.assertTrue(service.get('SYSTEM','MIO_REPORT_POLICY')['analysis'])

    def test_role_migration_conflict_does_not_partially_write_any_persona(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import apply_persona_role_plan as migration
        actors=self.migration_actors();self.table.delete_item(Key={'pk':'SYSTEM','sk':'DOMAIN_ROLE_PLAN'});_,actions=migration.operations(actors,self.now)
        self.table.update_item(Key={'pk':'PERSONAS','sk':actors[0]['id']},UpdateExpression='SET revision = :new',ExpressionAttributeValues={':new':99})
        with self.assertRaises(Exception):service.transaction(actions)
        self.assertIsNone(service.get('SYSTEM','DOMAIN_ROLE_PLAN'))
        self.assertEqual(service.catalog('DOMAIN_POLICY'),[])
        for actor in actors[1:]:self.assertEqual(service.get('PERSONAS',actor['id'])['revision'],actor['revision'])

    def test_cancel_releases_breaking_assignment_for_another_valid_persona(self):
        r=self.target('アニメ新作便のつむぎ')
        task=self.execute(self.value(r))['task']
        other=next(x for x in roles.ROLES if x['name']=='VTuber通信のすい')
        self.table.put_item(Item={**service.get('PERSONAS',r['id']),'id':other['id'],'sk':other['id']})
        w.revise(service,r['domain'],task['id'],{'revision':1,'cancel':True})
        second=self.execute(self.value(other))['task']
        self.assertNotEqual(second['id'],task['id'])
        self.assertEqual(second['state'],'queued')

    def test_role_migration_preserves_other_concurrently_added_personas(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import apply_persona_role_plan as migration
        actors=self.migration_actors();self.table.delete_item(Key={'pk':'SYSTEM','sk':'DOMAIN_ROLE_PLAN'})
        extra={**actors[0],'id':str(uuid.uuid4()),'sk':str(uuid.uuid4()),'name':'別作業の新担当'}
        extra['sk']=extra['id'];self.table.put_item(Item=extra)
        self.table.put_item(Item={'pk':'SYSTEM','sk':'PERSONA_COUNT','personaCount':27})
        updated,actions=migration.operations(actors+[extra],self.now)
        service.transaction(actions)
        self.assertEqual(len(updated),26)
        self.assertEqual(service.get('PERSONAS',extra['id']),extra)
        self.assertEqual(len(service.catalog('PERSONAS')),27)

    def test_tool_rpc_results_are_isolated_between_owner_profiles(self):
        import user_profiles
        self.target('ミオ')
        call={'name':'recent_posts','arguments':{},'requestId':str(uuid.uuid4())}
        profiles=[{'id':str(uuid.uuid4()),'legacy':False} for _ in range(2)]
        for i,profile in enumerate(profiles):
            self.table.put_item(Item={'pk':'USER#'+profile['id']+'#WORKSPACE_POSTS','sk':'00000000000000000001',
                'id':str(uuid.uuid4()),'role':'human','body':'profile '+str(i),'createdAt':self.now.isoformat()})
        first=mio_agent.tool_rpc(user_profiles.Scope(service,profiles[0]),call)
        second=mio_agent.tool_rpc(user_profiles.Scope(service,profiles[1]),call)
        self.assertEqual(first['workspacePosts'][0]['body'],'profile 0')
        self.assertEqual(second['workspacePosts'][0]['body'],'profile 1')

    def test_shared_background_document_is_not_an_exclusive_public_topic(self):
        self.target();actor=service.get('PERSONAS',self.actor_id)
        doc={'id':'common-guide','sha256':'v1','title':'共通の参考資料'}
        self.assertEqual(roles.publication_actions(service,actor,[doc],'one'),[])
        self.assertEqual(roles.fresh_sources(service,actor,[doc]),[doc])

    def test_explicit_new_value_allows_additional_analysis_but_not_repeated_breaking(self):
        self.target();actor=service.get('PERSONAS',self.actor_id)
        source={'id':'source','url':'https://example.com/announcement','sha256':'same'}
        service.transaction(roles.publication_actions(service,actor,[source],'first'))
        self.assertEqual(roles.fresh_sources(service,actor,[source]),[])
        additional={**actor,'_coordinationValue':'公式制作資料から背景美術の工程の違いを確認する'}
        self.assertEqual(roles.fresh_sources(service,additional,[source]),[source])
        breaking={**actor,'_coordinationPurpose':'速報'}
        service.transaction(roles.publication_actions(service,breaking,[source],'breaking'))
        self.assertEqual(roles.fresh_sources(service,{**breaking,'_coordinationValue':'言い換えた速報を追加したいという指示'},[source]),[])
