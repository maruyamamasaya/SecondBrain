import ast
from concurrent.futures import ThreadPoolExecutor
import importlib.util
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import persona_digest_adapter as adapter
import digest_reservation as reservation
import daily_persona_digest as digest

class AdapterTests(unittest.TestCase):
    def subject(self, pages, fail=False):
        table=Mock(); table.query.side_effect=pages
        def get(pk,sk):
            if fail: raise RuntimeError('PRIVATE')
            return {'enabled':False} if pk=='SYSTEM' else {'following':True}
        return SimpleNamespace(services=lambda:(table,None,None), get=get, DEFAULT_SETTINGS={}),table

    def test_pages_counts_last_time_and_explicit_pause(self):
        pages=[{'Items':[{'id':'a','name':'A','enabled':True},{'id':'b','name':'B','enabled':True}]},
               {'Items':[{'id':'p','personaId':'a','createdAt':'2026-11-26T01:00:00+00:00'}], 'LastEvaluatedKey':{'pk':'POSTS','sk':'next'}},
               {'Items':[{'id':'old','personaId':'b','createdAt':'2026-11-24T01:00:00+00:00'}]}]
        s,table=self.subject(pages)
        result=adapter.collect(s,'2026-11-26',public_candidates=[{'id':'p','public':True,'publicTitle':'公開見出し','publicDescription':'既存の説明'}])
        self.assertEqual([p['count'] for p in result['personas']],[1,0])
        self.assertEqual(result['personas'][1]['lastConfirmedPostAt'],'2026-11-24T01:00:00+00:00')
        self.assertEqual(result['personas'][0]['operationStatus'],'paused')
        self.assertEqual(result['recommendationShortfall'],2)
        self.assertIn('あと2件不足',digest.render(result))
        for call in table.query.call_args_list:
            self.assertNotIn('body',call.kwargs['ProjectionExpression'])
            self.assertNotIn('archive',call.kwargs['ProjectionExpression'])

    def test_failure_and_bound_are_not_zero_or_pause(self):
        for tail in [RuntimeError('PRIVATE'), {'Items':[], 'LastEvaluatedKey':{'sk':'next'}}]:
            s,_=self.subject([{'Items':[{'id':'a','name':'A'}]},tail],fail=True)
            result=adapter.collect(s,'2026-11-26',max_pages=1)
            self.assertIsNone(result['personas'][0]['count'])
            self.assertEqual(result['personas'][0]['operationStatus'],'unknown')
            self.assertEqual(result['personas'][0]['lastPostStatus'],'unavailable')
            self.assertNotIn('PRIVATE',str(result))

    def test_no_public_candidate_does_not_use_body_or_count_as_missing(self):
        s,_=self.subject([{'Items':[{'id':'a','name':'A'}]},
            {'Items':[{'id':'p','personaId':'a','createdAt':'2026-11-26T00:00:00Z','body':'PRIVATE'}]}])
        result=adapter.collect(s,'2026-11-26')
        self.assertEqual(result['personas'][0]['count'],1)
        self.assertEqual(result['recommendations'],[])
        self.assertNotIn('PRIVATE',str(result))

    def test_formal_route_delegates_without_other_service_calls(self):
        source=Path(__file__).resolve().parents[1]/'src/service.py'
        node=next(n for n in ast.parse(source.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='route')
        fake=SimpleNamespace()
        namespace={'__name__':'digest_fake_service'}
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),namespace)
        with patch.dict(sys.modules,{'digest_fake_service':fake}), patch.object(adapter,'collect',return_value={'safe':True}) as collect:
            self.assertEqual(namespace['route']('GET','/v1/persona-daily-digest',{'queryStringParameters':{'day':'2026-11-26'}}),{'safe':True})
            collect.assert_called_once_with(fake,'2026-11-26')

    def test_atomic_reservation_two_connections_and_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path=str(Path(directory)/'ledger.db')
            with sqlite3.connect(path) as db: reservation.initialize(db)
            def attempt(_):
                with sqlite3.connect(path,timeout=5) as db:
                    return reservation.reserve(db,'2026-11-26','fake-owner','fake-space')
            with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(attempt,range(2)))
            self.assertEqual(sorted(p['status'] for p in results),['hold','reserved'])
            winner=next(p for p in results if p['status']=='reserved')
            with sqlite3.connect(path) as db:
                self.assertFalse(reservation.mark_sent(db,winner['key'],'wrong-token'))
                self.assertTrue(reservation.mark_sent(db,winner['key'],winner['token']))
            self.assertEqual(attempt(0)['status'],'hold')
