import json
import unittest
import uuid
from moto import mock_aws
import test_backend
import service
from domain import Invalid


@mock_aws
class LetterTests(unittest.TestCase):
    setUp = test_backend.BackendTests.setUp
    tearDown = test_backend.BackendTests.tearDown

    def value(self):
        return {'personaID': str(uuid.uuid4()), 'senderName': '差出人', 'body': '既存のレター本文',
                'createdAt': '2026-11-22T01:02:03.000Z', 'matchReason': '届いた理由'}

    def put(self, uid, value):
        return service.app_route('PUT', '/v1/app/letters/'+uid, {'body': json.dumps(value)})

    def test_retry_keeps_original_and_remote_read_receipt(self):
        uid = str(uuid.uuid4())
        value = self.value()
        self.assertIsNone(self.put(uid, value)['readAt'])
        self.assertIsNone(self.put(uid, value)['readAt'])
        result = service.route('PUT', '/v1/letters/'+uid+'/read', {'body': '{}'})
        self.assertTrue(result['readAt'])
        self.assertEqual(self.put(uid, value)['readAt'], result['readAt'])
        listing = service.route('GET', '/v1/letters', {})
        self.assertEqual(len(listing['items']), 1)
        self.assertEqual(listing['items'][0]['readAt'], result['readAt'])
        with self.assertRaises(Invalid):
            self.put(uid, {**value, 'body': '異なる内容'})
        self.assertNotIn('thoughtIDs', listing['items'][0])

    def test_invalid_inputs_do_not_write(self):
        for field, value in [('createdAt', 'yesterday'), ('createdAt','2026-01-01'), ('body',''), ('body','a'*4001), ('personaID','bad')]:
            with self.assertRaises(Invalid):
                self.put(str(uuid.uuid4()), {**self.value(), field:value})
        self.assertEqual(service.route('GET', '/v1/letters', {})['items'], [])
        with self.assertRaises(Invalid):
            service.route('PUT', '/v1/letters/'+str(uuid.uuid4())+'/read', {})

    def test_page_boundary_and_article_admin_equivalence(self):
        for _ in range(21):
            self.put(str(uuid.uuid4()), self.value())
        first = service.route('GET', '/v1/letters', {})
        second = service.route('GET', '/v1/letters', {'queryStringParameters': {'after': first['after']}})
        self.assertTrue(first['hasMore'])
        self.assertEqual(len(first['items']), 20)
        self.assertEqual(len(second['items']), 1)
        self.assertNotIn(second['items'][0]['id'], [i['id'] for i in first['items']])
        self.assertEqual(service.route('GET','/v1/articles',{}), service.app_route('GET','/v1/app/articles',{}))

    def test_scope_and_owner_are_enforced(self):
        for sub,scope,path in [('other','secondbrain/admin','/v1/letters'),('owner-sub','secondbrain/app','/v1/letters'),('owner-sub','secondbrain/admin','/v1/app/letters/'+str(uuid.uuid4()))]:
            event={'rawPath':path,'requestContext':{'http':{'method':'GET' if path=='/v1/letters' else 'PUT'},'authorizer':{'jwt':{'claims':{'sub':sub,'scope':scope}}}}}
            self.assertEqual(service.api(event,None)['statusCode'],403)

    def test_erased_persona_cannot_restore_old_letter_or_index_copy(self):
        value=self.value();uid=str(uuid.uuid4())
        self.table.put_item(Item={'pk':'ERASED_PERSONAS','sk':value['personaID']})
        with self.assertRaisesRegex(Invalid,'削除済みAI'):
            self.put(uid,value)
        self.assertNotIn('Item',self.table.get_item(Key={'pk':'AI_LETTER','sk':uid}))
        self.assertEqual(service.route('GET','/v1/letters',{})['items'],[])

    def test_erasure_marker_winning_a_race_rolls_back_both_letter_copies(self):
        from unittest.mock import patch
        from botocore.exceptions import ClientError
        value=self.value();uid=str(uuid.uuid4())
        self.table.put_item(Item={'pk':'ERASED_PERSONAS','sk':value['personaID']})
        real_get=service.get
        with patch.object(service,'get',side_effect=lambda pk,sk: None if pk=='ERASED_PERSONAS' else real_get(pk,sk)):
            with self.assertRaises(ClientError):self.put(uid,value)
        self.assertNotIn('Item',self.table.get_item(Key={'pk':'AI_LETTER','sk':uid}))
        self.assertEqual(service.route('GET','/v1/letters',{})['items'],[])
