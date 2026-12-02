import sys
import unittest
from pathlib import Path
from copy import deepcopy
from boto3.dynamodb.types import TypeSerializer
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from reorganize_personas import deletion_actions


class ReorganizationTests(unittest.TestCase):
    def setUp(self):
        encode = TypeSerializer().serialize
        rows = [dict(pk='PERSONAS', sk='a', id='a', name='削除', revision=3),
                dict(pk='PERSONAS', sk='b', id='b', name='保持', revision=9),
                dict(pk='SYSTEM', sk='PERSONA_COUNT', personaCount=2)]
        self.snapshot = dict(table='test', items=[{k: encode(v) for k, v in r.items()} for r in rows])

    def test_only_requested_persona_and_follow_are_deleted_with_revision_and_counter_guards(self):
        before = deepcopy(self.snapshot)
        actions, targets = deletion_actions(self.snapshot, ['削除'])
        self.assertEqual(len(actions), 3)
        self.assertEqual(targets[0]['name'], '削除')
        self.assertEqual(actions[0]['Delete']['ExpressionAttributeValues'][':r'], {'N': '3'})
        self.assertEqual(actions[1]['Delete']['Key'], {'pk': {'S': 'PERSONA_FOLLOWS'}, 'sk': {'S': 'a'}})
        self.assertEqual(actions[-1]['Update']['ExpressionAttributeValues'], {':next': {'N': '1'}, ':old': {'N': '2'}})
        self.assertNotIn('POST', str(actions))
        self.assertEqual(self.snapshot, before)

    def test_missing_target_incomplete_snapshot_and_empty_plan_are_rejected(self):
        for names in ([], ['不明'], ['削除', '削除']):
            with self.assertRaises(ValueError):
                deletion_actions(self.snapshot, names)
        self.snapshot['items'][-1]['personaCount'] = {'N': '3'}
        with self.assertRaises(ValueError):
            deletion_actions(self.snapshot, ['削除'])

class ConsolidationPlanTests(unittest.TestCase):
    def test_selected_representatives_inherit_sources_and_news_generation_is_off(self):
        from persona_consolidation_plan import build, MERGES
        from domain import source_settings
        import uuid
        from boto3.dynamodb.types import TypeSerializer
        names=set(MERGES)|{n for rows in MERGES.values() for n in rows}|{'ミオ','ことばと今','小民藝だより','YouTube・VTuber新着','YouTube・歌ってみた新着'}
        rows=[dict(pk='PERSONAS',sk=str(uuid.uuid5(uuid.NAMESPACE_URL,n)),id=str(uuid.uuid5(uuid.NAMESPACE_URL,n)),name=n,revision=1,enabled=True,instructions='人物像',topics='公開情報',externalSearchEnabled=True,externalSearchTopics='公開情報',externalSearchDomains=[],publicFeedSourceIds=[n],youtubeSettings={'channelIds':[]}) for n in names]
        enc=TypeSerializer().serialize
        deleted,updates=build({'items':[{k:enc(v) for k,v in r.items()} for r in rows]},['00000000-0000-0000-0000-000000000123'])
        by_name={r['name']:r for r in updates}
        self.assertEqual(len(deleted),15)
        self.assertFalse(any(r['generateImages'] for r in updates))
        self.assertEqual(by_name['ミオ']['documentIds'],['00000000-0000-0000-0000-000000000123'])
        self.assertEqual(by_name['ミオ']['id'],str(uuid.uuid5(uuid.NAMESPACE_URL,'ミオ')))
        self.assertIn('ひな｜ポケモン便り',by_name['ポケモン便りのココ']['publicFeedSourceIds'])
        self.assertEqual(by_name['YouTube・歌ってみた新着']['youtubeSettings']['minViews'],0)
        self.assertGreater(len(by_name['YouTube・VTuber新着']['youtubeSettings']['channelIds']),3)
        for row in updates:source_settings(row)
