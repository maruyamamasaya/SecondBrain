import copy
import sys
import unittest
from pathlib import Path
from datetime import datetime,timedelta,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import official_watch as w
import public_feeds as f
import persona_monitoring as m
NOW=datetime(2026,11,23,4,tzinfo=timezone.utc)

class OfficialWatchTests(unittest.TestCase):
    def source(self,identity):return next(s for s in f.SOURCES if s['id']==identity)
    def test_museum_dates_hosts_and_structure_are_checked(self):
        raw=b'<ul><li><div>2026/11/23</div><a href="/information/notice.html">\xe8\x87\xa8\xe6\x99\x82\xe4\xbc\x91\xe9\xa4\xa8</a></li></ul>'
        source=self.source('tobikan-emergency')
        items=w.parse(raw,source,NOW)
        self.assertEqual(len(items),1);self.assertEqual(items[0]['publicationPrecision'],'day')
        self.assertEqual(items[0]['url'],'https://www.tobikan.jp/information/notice.html')
        with self.assertRaises(ValueError):w.parse(raw.replace(b'/information/notice.html',b'https://evil.test/a'),source,NOW)
        with self.assertRaises(ValueError):w.parse(b'<html>new design</html>',source,NOW)

    def test_initial_baseline_is_not_new_alert_and_304_does_not_retimestamp(self):
        source=self.source('tobikan-emergency')
        raw='<ul><li><div>2026/11/23</div><a href="/a">臨時休館のお知らせ</a></li></ul>'.encode()
        items=w.observations(w.parse(raw,source,NOW),{},NOW)
        actor={'id':'e0ec537e-24e8-552d-91f1-a8b819c985cc'}
        def feeds(items):return {'enabled':True,'sources':[{**source,'state':'ok','stale':False,'checkedAt':NOW.isoformat(),'items':items}]}
        self.assertEqual(m.urgent_items(actor,feeds(items),NOW),[])
        old={'checkedEpoch':int(NOW.timestamp()),'items':items}
        later=NOW+timedelta(minutes=10)
        same=w.observations(w.parse(raw,source,later),old,later)
        self.assertIsNone(same[0]['observedAt'])
        updated=w.observations(w.parse(raw.replace('臨時休館'.encode(),'臨時休室'.encode()),source,later),old,later)
        self.assertEqual(updated[0]['observedAt'],later.isoformat())
        self.assertEqual(len(m.urgent_items(actor,feeds(updated),later)),1)
        frozen=w.observations(copy.deepcopy(updated),{'checkedEpoch':int(later.timestamp()),'items':updated},later+timedelta(minutes=10))
        self.assertEqual(frozen[0]['observedAt'],later.isoformat())

    def test_recall_routes_once_to_relevant_field_and_records_publication_precision(self):
        source=self.source('caa-recall-emergency')
        raw='<table><tr><td>2026/11/23 被服品</td><td><a href="/result/detail.php?rcl=1">衣類シャツ - 回収</a></td></tr></table>'.encode()
        items=w.observations(w.parse(raw,source,NOW),{'checkedEpoch':1,'items':[]},NOW)
        self.assertEqual(m.recall_actor(items[0]),'fc432123-7a34-5144-b39c-2d18dcd4de3e')
        view={'enabled':True,'sources':[{**source,'state':'ok','stale':False,'checkedAt':NOW.isoformat(),'items':items}]}
        matched=[]
        for identity in m.EXTRA_SOURCES:
            if m.urgent_items({'id':identity},view,NOW):matched.append(identity)
        self.assertEqual(matched,['fc432123-7a34-5144-b39c-2d18dcd4de3e'])
        self.assertEqual(m.recall_actor({'title':'食器 カップの回収'}),'9594a323-3d2f-595e-90c3-b16197db0686')
        self.assertEqual(m.recall_actor({'title':'スマートフォンのリコール'}),'9640e019-a722-5bf4-b78d-296f006e62a9')

    def test_all_eight_have_defined_official_coverage_and_monitor_only_sources(self):
        for identity in m.EXTRA_SOURCES:self.assertTrue(m.official_ids({'id':identity}))
        for identity in ['mingeikan-emergency','tobikan-emergency','mot-emergency','caa-recall-emergency']:
            self.assertTrue(self.source(identity)['monitorOnly'])
