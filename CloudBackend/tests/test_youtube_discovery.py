import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from xml.sax.saxutils import escape
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / 'src'), str(Path(__file__).resolve().parents[1] / 'scripts')]
import youtube_discovery as yt
from domain import Invalid, source_settings, MAX_PERSONAS
from register_youtube_personas import entries, register, SUISEI
import test_backend as fixture
from moto import mock_aws
import boto3
import service

NOW = datetime(2026, 11, 19, 3, tzinfo=timezone.utc)

def feed(videos, channel=SUISEI):
    rows = []
    for video in videos:
        identity, title, age, views = video
        published = (NOW - timedelta(hours=age)).isoformat() if isinstance(age, (int, float)) else age
        rows.append(f'<entry><yt:videoId>{identity}</yt:videoId><yt:channelId>{channel}</yt:channelId><title>{escape(title)}</title><author><name>本人</name></author><published>{published}</published><media:group><media:community><media:statistics views="{views}"/></media:community></media:group></entry>')
    return (f'<feed xmlns="{yt.NS["a"]}" xmlns:yt="{yt.NS["yt"]}" xmlns:media="{yt.NS["m"]}"><author><uri>https://www.youtube.com/channel/{channel}</uri></author>'+''.join(rows)+'</feed>').encode()

class DiscoveryTests(unittest.TestCase):
    def test_exact_24h_boundary_future_unknown_views_and_dates_fail_closed(self):
        raw=feed([('aaaaaaaaaaa','境界',24,1000),('bbbbbbbbbbb','古い',24.001,50000),('ccccccccccc','未来',-0.1,50000),('ddddddddddd','日時なし','2026-11-19',50000),('eeeeeeeeeee','再生不明',1,''),('fffffffffff','少ない',1,999)])
        found=yt.parse(raw,SUISEI,yt.settings({}),NOW)
        self.assertEqual([v['title'] for v in found],['境界'])
        self.assertEqual(found[0]['publishedAt'],(NOW-timedelta(hours=24)).isoformat())

    def test_terms_ranking_used_video_and_partial_fetch_failure(self):
        actor=entries(NOW)[2]
        raw=feed([('aaaaaaaaaaa','新曲 cover',2,3000),('bbbbbbbbbbb','歌ってみた',1,2500),('ccccccccccc','炎上 歌ってみた',1,90000),('ddddddddddd','ゲーム実況',1,99000)])
        def reader(channel):
            if channel!=SUISEI:raise OSError('unavailable')
            return raw
        result=yt.discover(actor,NOW,reader)
        self.assertEqual(result[0]['videoId'],'bbbbbbbbbbb')
        self.assertNotIn('_score',result[0])
        result=yt.discover(actor,NOW,reader,used=lambda v:v=='bbbbbbbbbbb')
        self.assertEqual(result[0]['videoId'],'aaaaaaaaaaa')
        self.assertEqual(yt.body(result),'新曲 cover\nhttps://www.youtube.com/watch?v=aaaaaaaaaaa')

    def test_rejects_host_injection_wrong_channel_entities_and_invalid_settings(self):
        for value in [{'channelIds':['https://localhost/']},{'maxAgeHours':25},{'maxAgeHours':True},{'minViews':-1},{'includeTerms':['']},{'unknown':1}]:
            with self.assertRaises(Invalid):yt.settings(value)
        with self.assertRaises(ValueError):yt.parse(feed([], 'UC'+'a'*22),SUISEI,yt.settings({}),NOW)
        with self.assertRaises(ValueError):yt.parse(b'<!DOCTYPE x><feed/>',SUISEI,yt.settings({}),NOW)
        with self.assertRaises(Invalid):source_settings({'externalSearchEnabled':True,'externalSearchTopics':'動画','externalSearchMode':'youtube'})

    def test_three_personas_assets_headers_and_no_generated_images(self):
        people=entries(NOW)
        self.assertEqual(len(people),3)
        self.assertEqual([p['id'] for p in people],[p['id'] for p in entries()])
        for item in people:
            self.assertFalse(item['generateImages'])
            self.assertEqual(item['publicFeedSourceIds'],[])
            self.assertEqual(item['youtubeSettings']['maxAgeHours'],24)
            self.assertEqual(item['youtubeSettings']['minViews'],1000)
            self.assertEqual(item['externalSearchMode'],'youtube')
            self.assertLessEqual(len(item['displayTitle']),10)
            self.assertLessEqual(len(item['introduction']),18)
            self.assertIn(item['headerTemplateId'],['city','mint','lavender'])

@mock_aws
class YoutubeIntegrationTests(unittest.TestCase):
    setUp=fixture.BackendTests.setUp
    tearDown=fixture.BackendTests.tearDown
    request=fixture.BackendTests.request
    app_request=fixture.BackendTests.app_request
    prepare=fixture.BackendTests.prepare

    def test_legacy_put_and_backup_preserve_new_settings_and_conflict(self):
        self.prepare();path='/v1/personas/'+self.actor_id
        actor=entries(self.now)[0]
        update={k:actor[k] for k in ['name','instructions','topics','enabled','externalSearchEnabled','externalSearchTopics','externalSearchMode','youtubeSettings']}
        code,saved=self.request('PUT',path,{**update,'revision':1})
        self.assertEqual(code,200)
        code,saved=self.app_request('PUT','/v1/app/personas/'+self.actor_id,{'name':actor['name'],'instructions':'保持','topics':'動画','enabled':True,'revision':2})
        self.assertEqual(code,200)
        self.assertEqual(saved['youtubeSettings'],actor['youtubeSettings'])
        self.assertEqual(saved['externalSearchMode'],'youtube')
        self.assertEqual(self.request('PUT',path,{**update,'revision':1})[0],409)
        import persona_backup
        projected=persona_backup.project(self.table.get_item(Key={'pk':'PERSONAS','sk':self.actor_id})['Item'])
        self.assertEqual(projected['youtubeSettings'],actor['youtubeSettings'])
        self.assertEqual(projected['externalSearchMode'],'youtube')

    def test_registration_capacity_atomic_and_repeat_preserves_changes(self):
        self.table.put_item(Item={'pk':'SYSTEM','sk':'PERSONA_COUNT','personaCount':MAX_PERSONAS-3})
        people=entries(self.now)
        self.assertEqual(register(self.table,boto3.client('dynamodb'),people,'test-table'),3)
        self.assertEqual(register(self.table,boto3.client('dynamodb'),people,'test-table'),0)
        self.assertEqual(int(self.table.get_item(Key={'pk':'SYSTEM','sk':'PERSONA_COUNT'})['Item']['personaCount']),MAX_PERSONAS)
        for p in people:self.assertTrue(self.table.get_item(Key={'pk':'PERSONA_FOLLOWS','sk':p['id']})['Item']['following'])

    def test_worker_publishes_exact_title_without_ai_or_images_then_dedupes(self):
        self.prepare()
        actor=entries(self.now)[0]
        existing=self.table.get_item(Key={'pk':'PERSONAS','sk':self.actor_id})['Item']
        self.table.put_item(Item={**existing,**{k:v for k,v in actor.items() if k not in ('pk','sk','id','archive')},'id':self.actor_id,'revision':1})
        raw=feed([('aaaaaaaaaaa','新着タイトル',2,3000)])
        with patch.object(yt,'read_feed',side_effect=lambda channel:raw if channel==SUISEI else feed([],channel)),patch.object(service,'call_openai') as ai,patch('media.prepare') as image:
            result=service.worker({'scheduledAt':self.now.isoformat()},None)
            self.assertEqual(result['state'],'posted')
            ai.assert_not_called();image.assert_not_called()
            posts=service.query('POSTS')[0]
            self.assertEqual(posts[0]['body'],'新着タイトル\nhttps://www.youtube.com/watch?v=aaaaaaaaaaa')
            self.assertEqual(posts[0]['sources'][0]['viewCount'],3000)
            self.assertIsNotNone(service.get('YOUTUBE_USED',self.actor_id+'#aaaaaaaaaaa'))
            self.assertEqual(service.search_specialty({**actor,'id':self.actor_id},'test-model',self.now),([],{}))

    def test_empty_results_skip_without_ai(self):
        self.prepare()
        existing=self.table.get_item(Key={'pk':'PERSONAS','sk':self.actor_id})['Item']
        actor=entries(self.now)[0]
        self.table.put_item(Item={**existing,**{k:v for k,v in actor.items() if k not in ('pk','sk','id','archive')},'id':self.actor_id,'revision':1})
        with patch.object(yt,'read_feed',side_effect=OSError('failed')),patch.object(service,'call_openai') as ai:
            self.assertEqual(service.worker({'scheduledAt':self.now.isoformat()},None)['state'],'skipped')
            ai.assert_not_called()
            self.assertEqual(service.query('POSTS')[0],[])

    def test_manual_request_uses_feed_without_generation(self):
        self.prepare()
        import workspace, uuid
        existing=self.table.get_item(Key={'pk':'PERSONAS','sk':self.actor_id})['Item']
        actor=entries(self.now)[0]
        self.table.put_item(Item={**existing,**{k:v for k,v in actor.items() if k not in ('pk','sk','id')},'id':self.actor_id,'revision':1})
        identity=str(uuid.uuid4())
        with patch.object(workspace,'dispatch',return_value=True):
            code,_=self.request('POST','/v1/workspace/posts',{'id':identity,'personaId':self.actor_id,'body':'おすすめは？'})
        self.assertEqual(code,200)
        with patch.object(yt,'read_feed',side_effect=OSError('unavailable')),patch.object(service,'request_openai') as ai:
            self.assertEqual(service.worker({'kind':'workspace-reply','messageId':identity},None)['state'],'completed')
            ai.assert_not_called()
        replies=self.request('GET','/v1/workspace/threads/'+identity)[1]['items']
        self.assertIn('確認できませんでした',replies[-1]['body'])

if __name__=='__main__':unittest.main()

class BroadDiscoveryTests(unittest.TestCase):
    def test_modes_and_large_directory_validate_without_changing_legacy_defaults(self):
        self.assertEqual(yt.settings({'discoveryMode':'covers','minViews':0})['discoveryMode'],'covers')
        with self.assertRaises(Invalid):yt.settings({'discoveryMode':'arbitrary'})
        config=yt.settings({'channelIds':['UC'+str(i).zfill(22) for i in range(70)],'discoveryMode':'hololive'})
        self.assertEqual(len(config['channelIds']),70)
        self.assertNotIn('discoveryMode',yt.settings({}))

    def test_hololive_uses_all_cached_channels_and_never_reads_network(self):
        from unittest.mock import MagicMock
        channels=json.loads(Path(yt.__file__).with_name('youtube_hololive_channels.json').read_text())['talents']
        expected={c for r in channels for c in r['channelIds']}
        table=MagicMock()
        video=dict(videoId='aaaaaaaaaaa',publishedAt=NOW.isoformat(),viewCount=3000,title='本人の動画',url='https://www.youtube.com/watch?v=aaaaaaaaaaa')
        table.get_item.return_value={'Item':{'videos':[video]}}
        reader=MagicMock()
        actor={'youtubeSettings':{'discoveryMode':'hololive','minViews':1000}}
        self.assertEqual(len(yt.discover(actor,NOW,reader=reader,table=table)),1)
        self.assertEqual({c.kwargs['Key']['sk'] for c in table.get_item.call_args_list},expected)
        reader.assert_not_called()

    def test_cached_dynamodb_number_can_reach_post_prompt_without_type_error(self):
        from decimal import Decimal
        from unittest.mock import MagicMock
        from domain import build_prompt
        video=dict(id='youtube-aaaaaaaaaaa',videoId='aaaaaaaaaaa',sha256='hash',
            publishedAt=NOW.isoformat(),viewCount=Decimal('3000'),title='本人の動画',
            url='https://www.youtube.com/watch?v=aaaaaaaaaaa')
        table=MagicMock();table.get_item.return_value={'Item':{'videos':[video]}}
        actor=dict(id='test',name='動画の新着',instructions='原題とURLを紹介',topics='VTuber',
            youtubeSettings={'discoveryMode':'hololive','minViews':1000})
        found=yt.discover(actor,NOW,table=table)
        self.assertIs(type(found[0]['viewCount']),int)
        self.assertIs(type(video['viewCount']),Decimal)
        _,prompt,refs=build_prompt(actor,[],[],web_sources=found)
        self.assertEqual(json.loads(prompt)['references'][0]['viewCount'],3000)
        self.assertEqual(refs[0]['url'],video['url'])

    def test_covers_can_discover_small_channels_and_verify_against_actual_feed(self):
        small='UC'+'s'*22
        actor={'youtubeSettings':{'discoveryMode':'covers','channelIds':[], 'minViews':0,'includeTerms':['cover']}}
        with patch.object(yt,'cover_channels',return_value=[small]):
            videos=yt.discover(actor,NOW,reader=lambda c:feed([('aaaaaaaaaaa','新人 cover',1,5)],small),request=object(),model='test')
        self.assertEqual(videos[0]['channelId'],small)
        self.assertEqual(videos[0]['viewCount'],5)

    def test_watch_identity_uses_player_details_not_recommended_channels(self):
        from unittest.mock import MagicMock
        response=MagicMock()
        response.read.return_value=('"channelId":"UC'+'x'*22+'";var ytInitialPlayerResponse = '+json.dumps({'videoDetails':{'videoId':'aaaaaaaaaaa','channelId':SUISEI}})+';').encode()
        opener=MagicMock();opener.open.return_value.__enter__.return_value=response
        with patch.object(yt,'build_opener',return_value=opener):
            self.assertEqual(yt.watch_channel('aaaaaaaaaaa'),SUISEI)
            self.assertIsNone(yt.watch_channel('bbbbbbbbbbb'))
