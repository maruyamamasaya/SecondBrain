import sys
import unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from purge_persona_content import plan,media_key_matches

A='11111111-1111-1111-1111-111111111111'
B='22222222-2222-2222-2222-222222222222'
H='00000000-0000-0000-0000-000000000001'
P='33333333-3333-3333-3333-333333333333'


class ContentErasureTests(unittest.TestCase):
    def fixture(self):
        return {'targetIds':[A],'keptIds':[B], 'rows':[
            {'pk':'POSTS','sk':'old','id':P,'personaId':A},
            {'pk':'POSTS','sk':'keep','id':'kept-post','personaId':B},
            {'pk':'PERSONA_HISTORY','sk':A},
            {'pk':'PERSONA_HISTORY','sk':B},
            {'pk':'POST_MEDIA','sk':P,'images':[{'key':f'media/{P}/0.jpg'}]},
            {'pk':'POST_VIEWS','sk':P},
            {'pk':'NEWS_USED','sk':'news','postId':P},
            {'pk':'DAILY','sk':'day'},
            {'pk':'MONTHLY_SPEND','sk':'month'},
            {'pk':'WORKSPACE_POST','sk':'human','id':'human','role':'human','personaId':H},
            {'pk':'WORKSPACE_THREADS','sk':'thread','personaId':A,'lastId':'human'},
            {'pk':'USER#profile#WORKSPACE_POST','sk':'ai','id':'ai','role':'ai','personaId':A},
            {'pk':'USER#profile#WORKSPACE_THREADS','sk':'other-thread','personaId':B,'lastId':'human'},
        ]}

    def test_target_content_caches_and_all_scoped_copies_are_selected_without_human_or_finance(self):
        survey=self.fixture();before=deepcopy(survey);result=plan(survey)
        keys={(r['pk'],r['sk']) for r in result['deletions']}
        self.assertIn(('POSTS','old'),keys)
        self.assertIn(('USER#profile#WORKSPACE_POST','ai'),keys)
        self.assertIn(('PERSONA_HISTORY',A),keys)
        self.assertNotIn(('PERSONA_HISTORY',B),keys)
        self.assertNotIn(('POSTS','keep'),keys)
        self.assertNotIn(('WORKSPACE_POST','human'),keys)
        self.assertFalse(any(k[0] in ('DAILY','MONTHLY_SPEND') for k in keys))
        self.assertEqual(len(result['detachThreads']),1)
        self.assertEqual(survey,before)

    def test_current_persona_and_human_targets_are_rejected(self):
        for target in (B,H):
            survey=self.fixture();survey['targetIds']=[target]
            with self.assertRaises(ValueError):plan(survey)

    def test_shared_media_and_unresolved_last_reply_stop_before_any_mutation(self):
        survey=self.fixture();survey['rows'].append({'pk':'POST_MEDIA','sk':'other','images':[{'key':f'media/{P}/0.jpg'}]})
        with self.assertRaises(ValueError):plan(survey)
        survey=self.fixture();survey['rows'][10]['lastId']=P
        with self.assertRaises(ValueError):plan(survey)

    def test_media_selection_cannot_escape_target_uuid_prefix(self):
        self.assertTrue(media_key_matches(f'media/{P}/0.jpg',{P}))
        for key in (f'documents/{P}/0.jpg',f'media/{B}/0.jpg',f'media/{P}/../x.jpg',f'media/{P}/1.png'):
            self.assertFalse(media_key_matches(key,{P}))
