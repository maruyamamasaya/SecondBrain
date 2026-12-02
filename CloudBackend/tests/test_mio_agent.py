import json
from datetime import datetime, timezone
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import mio_agent as m
from domain import Invalid


class MioTests(unittest.TestCase):
    def setUp(self):
        self.actor = dict(id=m.ACTOR_ID, name='ミオ', enabled=True, documentIds=['allowed'])
        self.s = SimpleNamespace(catalog=MagicMock(return_value=[dict(id='allowed', title='文学の資料', preview='本文の抜粋'),
              dict(id='denied', title='文学の非許可資料', preview='非公開')]), query=MagicMock(return_value=([], None)),
              get=MagicMock(return_value={}), services=MagicMock(return_value=(MagicMock(), None, None)))
        self.s.datetime = datetime
        self.s.timezone = timezone
        self.s.stamp = lambda: '2026-11-23T04:00:00+00:00'
        self.s.followed_persona_ids = lambda: {m.ACTOR_ID}
        docs = self.s.catalog.return_value
        self.s.catalog.side_effect = lambda pk: [self.actor] if pk == 'PERSONAS' else docs
        self.s.services.return_value[0].query.return_value = {'Items': []}

    def test_permission_identity_and_document_allowlist_are_enforced(self):
        result = m.execute(self.s, self.actor, 'find_documents', {'query': '文学'})
        self.assertEqual([d['id'] for d in result['documents']], ['allowed'])
        for actor, name, args in [(dict(id='other',enabled=True), 'recent_posts', {}),
                (self.actor, 'delete_persona', {}), (self.actor, 'recent_posts', {'profileId': 'other'}),
                (self.actor, 'find_documents', {'query': ''})]:
            with self.assertRaises(Invalid):m.execute(self.s, actor, name, args)

    def test_monitoring_refresh_is_bounded_to_mio_and_has_no_arbitrary_arguments(self):
        with patch.object(m.persona_monitoring, 'request_check', return_value={'state':'queued'}) as request:
            self.assertEqual(m.execute(self.s, self.actor, 'request_monitoring_check', {}), {'state':'queued'})
            request.assert_called_once_with(self.s)
            for actor, args in [(dict(id='other',enabled=True),{}),(self.actor,{'personaId':'other'})]:
                with self.assertRaises(Invalid):m.execute(self.s, actor, 'request_monitoring_check', args)
            self.assertEqual(request.call_count,1)

    def test_normal_rotation_reserves_mio_for_hourly_and_change_reports(self):
        others = [dict(id=str(i)) for i in range(25)]
        self.assertEqual(m.schedule(others + [self.actor]), others)
        self.assertEqual(m.schedule([self.actor]), [self.actor])
        self.assertEqual(m.schedule(others), others)

    def test_tool_loop_retains_output_calls_and_returns_aggregated_usage(self):
        first = {'output': [{'type': 'function_call', 'name': 'recent_posts', 'arguments': '{}', 'call_id': 'x'}], 'usage': {'input_tokens': 10}}
        second = {'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': '確認しました'}]}], 'usage': {'input_tokens': 20}}
        self.s.request_openai = MagicMock(side_effect=[first, second])
        payload = dict(instructions='案内',input=[{'role':'user','content':'状態を確認'}])
        result = m.respond(self.s, self.actor, payload)
        self.assertEqual(result['usage']['input_tokens'],30)
        sent = self.s.request_openai.call_args.args[0]
        self.assertEqual(sent['input'][-1]['type'],'function_call_output')
        self.assertEqual(len(payload['input']),1)
        self.assertFalse(any('delete' in t.get('name','') for t in sent['tools']))

    def test_repeated_function_calls_are_bounded_and_final_round_disables_tools(self):
        self.s.request_openai = MagicMock(return_value={'output':[{'type':'function_call','name':'delete_persona','arguments':'{}','call_id':'x'}]})
        with self.assertRaises(Invalid):m.respond(self.s,self.actor,dict(instructions='',input=[]))
        self.assertEqual(self.s.request_openai.call_count,3)
        self.assertEqual(self.s.request_openai.call_args.args[0]['tool_choice'],'none')

    def test_jst_time_and_actual_running_jobs_exclude_stale_cache_and_report_itself(self):
        from datetime import timedelta
        now=datetime.now(timezone.utc)
        jobs=[{'state':'running','personaId':'old','createdAt':(now-timedelta(minutes=20)).isoformat()},
              {'state':'running','personaId':'active','createdAt':now.isoformat()},
              {'state':'running','personaId':m.ACTOR_ID,'kind':'mio-report','createdAt':now.isoformat()}]
        self.s.query.side_effect=lambda pk,**kwargs: (jobs,None) if pk=='JOBS' else ([],None)
        self.s.get.return_value={}
        result=m.overview(self.s,self.actor)
        self.assertTrue(result['checkedAtJST'].endswith('+09:00'))
        self.assertEqual([j['personaId'] for j in result['currentRunningJobs']],['active'])
