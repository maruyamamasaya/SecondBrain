import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('digest', Path(__file__).resolve().parents[1]/'src/daily_persona_digest.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

class DigestTests(unittest.TestCase):
    def post(self, identity='one', **changes):
        return dict(id=identity, personaId='a', createdAt='2026-11-25T15:00:00Z', committed=True,
                    public=True, kind='post', publicTitle='公開見出し'+identity,
                    publicDescription='公開済みの短い説明', **changes)

    def test_counts_zero_unknown_and_jst_boundaries(self):
        personas=[{'id':i,'name':i} for i in 'abc']
        posts=[self.post(),self.post(),self.post('before')|{'createdAt':'2026-11-25T14:59:59Z'},
               self.post('after')|{'createdAt':'2026-11-26T15:00:00Z'}]
        digest=m.build('2026-11-26',personas,posts,{'a','b'})
        self.assertEqual([p['count'] for p in digest['personas']],[1,0,None])
        rendered=m.render(digest)
        self.assertIn('b：0件',rendered);self.assertIn('c：未取得',rendered)

    def test_private_uncommitted_deleted_tests_never_included(self):
        posts=[self.post(str(i))|changes for i,changes in enumerate([
            {'public':False},{'committed':False},{'kind':'memo'}, {'deleted':True},{'testRun':True}, {'public':None}])]
        digest=m.build('2026-11-26',[{'id':'a','name':'公開名'}],posts,{'a'})
        self.assertEqual(digest['personas'][0]['count'],0)
        self.assertEqual(digest['recommendations'],[])

    def test_max_three_dedup_and_no_body_fallback(self):
        posts=[self.post(str(i))|{'body':'PRIVATE_FULL_TEXT','path':'/private/source'} for i in range(6)]
        posts += [self.post('duplicate')|{'publicTitle':'公開見出し5'}]
        digest=m.build('2026-11-26',[{'id':'a','name':'公開名'}],posts,{'a'})
        self.assertEqual(len(digest['recommendations']),3)
        self.assertEqual(len({p['title'] for p in digest['recommendations']}),3)
        self.assertNotIn('PRIVATE',m.render(digest));self.assertNotIn('/private',m.render(digest))
        digest=m.build('2026-11-26',[{'id':'a','name':'公開名'}],
                       [self.post()|{'publicTitle':None,'publicDescription':None,'body':'PRIVATE'}],{'a'})
        self.assertEqual(digest['recommendations'],[])
        self.assertEqual(digest['personas'][0]['count'],1)

    def test_invalid_rows_do_not_turn_incomplete_data_into_zero(self):
        digest=m.build('2026-11-26',[{'id':'a','name':'a'}],[self.post()|{'createdAt':'invalid'}],{'a'})
        self.assertIsNone(digest['personas'][0]['count'])

    def test_same_period_receipt_prevents_resend_and_holds_unknown(self):
        plan=m.delivery_plan('2026-11-26','fake-owner','fake-space',{})
        self.assertEqual(plan['status'],'ready')
        for receipt,want in [('sent','already_sent'),('pending','hold'),('failed','hold'),('unknown','hold')]:
            self.assertEqual(m.delivery_plan('2026-11-26','fake-owner','fake-space',{plan['key']:receipt})['status'],want)
        self.assertNotEqual(plan['key'],m.delivery_plan('2026-11-27','fake-owner','fake-space',{})['key'])
        self.assertEqual(m.delivery_plan('2026-11-26',None,None,{})['status'],'unconfigured')
