import json
import unittest
import uuid
from unittest.mock import patch
from moto import mock_aws
import test_backend as fixture
import service
import workspace


@mock_aws
class UserProfileTests(unittest.TestCase):
    setUp = fixture.BackendTests.setUp
    tearDown = fixture.BackendTests.tearDown
    request = fixture.BackendTests.request

    def call(self, method, path, value=None, profile=None, scope='secondbrain/admin', subject='owner-sub'):
        event={'rawPath':path,'requestContext':{'http':{'method':method},'authorizer':{'jwt':{'claims':{'sub':subject,'scope':scope}}}},'queryStringParameters':{'profile':profile} if profile else {}}
        if value is not None: event['body']=json.dumps(value)
        result=service.api(event,None)
        return result['statusCode'],json.loads(result['body'])

    def profile(self, handle):
        code,data=self.call('POST','/v1/profiles',{'handle':handle,'displayName':handle,'revision':0,'iconJPEG':None})
        self.assertEqual(code,200,data)
        return data

    def test_validation_unique_rename_image_and_scope(self):
        first=self.profile('@Alice'); self.assertEqual(first['handle'],'alice');self.assertTrue(first['legacy'])
        second=self.profile('bob');self.assertFalse(second['legacy']);self.assertNotEqual(first['id'],second['id'])
        self.assertEqual(self.call('POST','/v1/profiles',{'handle':'alice','displayName':'重複','revision':0})[0],409)
        self.assertEqual(self.call('PUT','/v1/profiles/alice',{'handle':'changed','displayName':'変更','revision':1,'iconJPEG':'/9j/dGVzdA=='})[0],200)
        self.assertEqual(self.call('GET','/v1/profiles/alice')[0],400)
        self.assertEqual(self.call('GET','/v1/profiles/changed')[1]['revision'],2)
        self.assertEqual(self.call('PUT','/v1/profiles/changed',{'handle':'changed','displayName':'古い','revision':1})[0],400)
        self.assertEqual(self.call('GET','/v1/app/profiles/changed',scope='secondbrain/app')[0],200)
        self.assertEqual(self.call('GET','/v1/profiles',subject='other')[0],403)
        self.assertEqual(self.call('GET','/v1/app/profiles',scope='secondbrain/notes')[0],403)
        for handle in ('../path','ab','a'*31):
            self.assertEqual(self.call('POST','/v1/profiles',{'handle':handle,'displayName':'名前','revision':0})[0],400)

    def test_stable_uuid_keeps_posts_when_handle_is_renamed_and_reused(self):
        first=self.profile('alice')
        value={'id':str(uuid.uuid4()),'body':'元の著者の投稿'}
        self.assertEqual(self.call('POST','/v1/workspace/posts',value,profile=first['id'])[0],200)
        self.assertEqual(self.call('PUT','/v1/profiles/'+first['id'],{'handle':'renamed','displayName':'同じ著者','revision':1,'iconJPEG':None})[0],200)
        replacement=self.profile('alice')
        self.assertNotEqual(first['id'],replacement['id'])
        self.assertEqual(self.call('GET','/v1/profiles/'+first['id'])[1]['handle'],'renamed')
        self.assertEqual(self.call('GET','/v1/workspace/posts',profile=first['id'])[1]['items'][0]['body'],'元の著者の投稿')
        self.assertEqual(self.call('GET','/v1/workspace/posts',profile='alice')[1]['items'],[])

    def test_posts_threads_jobs_cursors_and_legacy_are_separate(self):
        identity=str(uuid.uuid4());value={'id':identity,'body':'元の投稿'}
        with patch.object(workspace,'dispatch',return_value=True):
            self.assertEqual(self.call('POST','/v1/workspace/posts',value)[0],200)
        self.profile('alice');self.profile('bob')
        self.assertEqual(len(self.call('GET','/v1/workspace/posts',profile='alice')[1]['items']),1)
        self.assertEqual(self.call('GET','/v1/workspace/posts',profile='bob')[1]['items'],[])
        self.assertEqual(self.call('GET','/v1/workspace/threads/'+identity,profile='bob')[0],400)
        self.assertEqual(self.call('POST','/v1/workspace/posts',{'id':str(uuid.uuid4()),'body':'別人','parentId':identity},profile='bob')[0],400)
        with patch.object(workspace,'dispatch',return_value=True):
            self.assertEqual(self.call('POST','/v1/workspace/posts',{'id':identity,'body':'別の領域'},profile='bob')[0],200)
        bob=self.call('GET','/v1/app/workspace/posts',profile='bob',scope='secondbrain/app')[1]
        self.assertEqual([p['body'] for p in bob['items']],['別の領域'])
        self.assertEqual(bob['items'][0]['sequence'],'00000000000000000001')
        self.assertEqual(self.call('GET','/v1/workspace/posts',profile='alice')[1]['items'][0]['body'],'元の投稿')
        self.assertEqual(self.call('GET','/v1/workspace/posts',profile='missing')[0],400)

    def test_worker_dispatch_keeps_profile_and_reply_is_private(self):
        self.profile('alice');bob=self.profile('bob')
        self.table.put_item(Item={'pk':'PERSONAS','sk':self.actor_id,'id':self.actor_id,'name':'AI','instructions':'簡潔','enabled':True})
        self.table.put_item(Item={'pk':'SYSTEM','sk':'SETTINGS','model':'test-model'})
        identity=str(uuid.uuid4())
        with patch.object(workspace,'dispatch',return_value=True) as dispatch:
            code,data=self.call('POST','/v1/workspace/posts',{'id':identity,'body':'秘密の相談','personaId':self.actor_id},profile='bob')
        self.assertEqual(code,200,data);self.assertEqual(dispatch.call_args.args[0].profile_id,bob['id'])
        response={'output':[{'type':'message','content':[{'type':'output_text','text':'返信です'}]}],'usage':{}}
        with patch.object(service,'request_openai',return_value=response):
            result=service.worker({'kind':'workspace-reply','messageId':identity,'profileId':bob['id']},None)
        self.assertEqual(result['state'],'completed')
        self.assertEqual(len(self.call('GET','/v1/workspace/posts',profile='bob')[1]['items']),2)
        self.assertEqual(self.call('GET','/v1/workspace/posts',profile='alice')[1]['items'],[])
        self.assertIsNone(self.call('GET','/v1/workspace/jobs/'+identity,profile='alice')[1]['job'])
