"""既存の人物・投稿を保つアイコン移行と差分同期の境界。"""
import base64
import hashlib
import json
import os
import sys
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import boto3
from moto import mock_aws
import service
import persona_assets


@mock_aws
class PersonaSyncTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, AWS_DEFAULT_REGION='ap-northeast-1', AWS_ACCESS_KEY_ID='testing',
                              AWS_SECRET_ACCESS_KEY='testing', TABLE_NAME='persona-sync-test', DOCUMENT_BUCKET='persona-sync-icons')
        self.env.start()
        self.table = boto3.resource('dynamodb').create_table(TableName='persona-sync-test', BillingMode='PAY_PER_REQUEST',
            AttributeDefinitions=[{'AttributeName': k, 'AttributeType': 'S'} for k in ('pk', 'sk')],
            KeySchema=[{'AttributeName': k, 'KeyType': v} for k, v in [('pk', 'HASH'), ('sk', 'RANGE')]])
        boto3.client('s3').create_bucket(Bucket='persona-sync-icons', CreateBucketConfiguration={'LocationConstraint': 'ap-northeast-1'})
        self.table.put_item(Item={'pk': 'SYSTEM', 'sk': 'OWNER', 'subject': 'owner'})
        service._services = None
        self.identity = str(uuid.uuid4())
        self.jpeg = b'\xff\xd8\xfforiginal-jpeg'

    def tearDown(self):
        service._services = None
        self.env.stop()

    def request(self, method, path, value=None, params=None, scope='secondbrain/admin', owner='owner'):
        event = {'rawPath': path, 'queryStringParameters': params or {}, 'requestContext': {
            'http': {'method': method}, 'authorizer': {'jwt': {'claims': {'sub': owner, 'scope': scope}}}}}
        if value is not None:
            event['body'] = json.dumps(value)
        response = service.api(event, None)
        return response['statusCode'], json.loads(response['body'])

    def config(self, revision=0, jpeg=None):
        value = {'name': '保存対象AI', 'instructions': '既存の人物像', 'topics': '資料', 'enabled': True, 'revision': revision}
        image = self.jpeg if jpeg is None else jpeg
        value['archive'] = json.dumps({'persona': {'id': self.identity, 'displayName': value['name'],
            'iconMIMEType': 'image/jpeg', 'iconData': base64.b64encode(image).decode()}})
        return value

    def create(self):
        status, _ = self.request('PUT', '/v1/personas/' + self.identity, self.config())
        self.assertEqual(status, 200)
        return service.get('PERSONAS', self.identity)

    def test_new_write_moves_exact_icon_and_legacy_detail_backup_still_work(self):
        item = self.create()
        self.assertNotIn('iconData', json.loads(item['archive'])['persona'])
        sha = hashlib.sha256(self.jpeg).hexdigest()
        self.assertEqual(item['icon']['sha256'], sha)
        saved = boto3.client('s3').get_object(Bucket='persona-sync-icons', Key=persona_assets.key(self.identity, sha))['Body'].read()
        self.assertEqual(saved, self.jpeg)
        status, old = self.request('GET', '/v1/app/personas/' + self.identity, scope='secondbrain/app')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(old['archive'])['persona']['iconData'], base64.b64encode(self.jpeg).decode())
        status, backup = self.request('GET', '/v1/persona-settings/export')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(backup['personas'][0]['archive'])['persona']['iconData'], base64.b64encode(self.jpeg).decode())
        status, preview = self.request('POST', '/v1/persona-settings/preview', {'backup': backup})
        self.assertEqual(status, 200)
        self.assertEqual(preview['unchanged'], 1)

    def test_manifest_small_batch_has_no_image_and_preserves_auth_boundary(self):
        original = self.create()
        status, manifest = self.request('GET', '/v1/app/personas', params={'sync': '1'}, scope='secondbrain/app')
        self.assertEqual(status, 200)
        self.assertEqual(set(manifest['items'][0]), {'id', 'revision', 'icon', 'syncToken'})
        self.assertLess(len(json.dumps(manifest)), 400)
        status, page = self.request('GET', '/v1/app/personas', params={'ids': self.identity}, scope='secondbrain/app')
        self.assertEqual(status, 200)
        self.assertEqual(page['items'][0]['id'], self.identity)
        self.assertNotIn('iconData', page['items'][0]['archive'])
        self.assertEqual(service.get('PERSONAS', self.identity), original)
        for scope in ['secondbrain/notes', 'secondbrain/admin']:
            self.assertEqual(self.request('GET', '/v1/app/personas', params={'sync': '1'}, scope=scope)[0], 403)
        self.assertEqual(self.request('GET', '/v1/app/personas', params={'sync': '1'}, scope='secondbrain/app', owner='other')[0], 403)
        for ids in [self.identity + ',' + self.identity, ','.join(str(uuid.uuid4()) for _ in range(21)), '../bad']:
            self.assertEqual(self.request('GET', '/v1/app/personas', params={'ids': ids}, scope='secondbrain/app')[0], 400)

    def test_icon_hash_owner_and_scope_validation(self):
        item = self.create(); sha = item['icon']['sha256']
        path = '/v1/app/personas/' + self.identity
        status, image = self.request('GET', path, params={'icon': sha}, scope='secondbrain/app')
        self.assertEqual(status, 200)
        self.assertEqual(base64.b64decode(image['jpeg']), self.jpeg)
        self.assertEqual(self.request('GET', path, params={'icon': 'a' * 64}, scope='secondbrain/app')[0], 400)
        self.assertEqual(self.request('GET', path, params={'icon': sha}, scope='secondbrain/notes')[0], 403)
        self.assertEqual(self.request('GET', path, params={'icon': sha}, scope='secondbrain/app', owner='other')[0], 403)
        boto3.client('s3').put_object(Bucket='persona-sync-icons', Key=persona_assets.key(self.identity, sha), Body=b'changed')
        self.assertEqual(self.request('GET', path, params={'icon': sha}, scope='secondbrain/app')[0], 400)

    def legacy_record(self):
        data = self.config(7)
        item = {'pk': 'PERSONAS', 'sk': self.identity, 'id': self.identity, **data, 'updatedAt': 'old', 'documentIds': []}
        self.table.put_item(Item=item)
        return item

    def test_migration_preview_is_read_only_apply_is_idempotent_and_keeps_related_records(self):
        old = self.legacy_record()
        for pk in ['POSTS', 'ARTICLES', 'PERSONA_FOLLOWS', 'PERSONA_HISTORY']:
            self.table.put_item(Item={'pk': pk, 'sk': self.identity, 'body': '保持する', 'following': True})
        route = '/v1/persona-assets/migrate'
        status, preview = self.request('POST', route, {'ids': [self.identity]})
        self.assertEqual(status, 200); self.assertTrue(preview['items'][0]['needsMigration'])
        self.assertEqual(service.get('PERSONAS', self.identity), old)
        self.assertEqual(boto3.client('s3').list_objects_v2(Bucket='persona-sync-icons')['KeyCount'], 0)
        self.assertEqual(self.request('POST', route, {'ids': [self.identity], 'apply': True})[0], 200)
        migrated = service.get('PERSONAS', self.identity)
        self.assertEqual(migrated['revision'], 8)
        for field in ['id', 'name', 'instructions', 'topics', 'enabled', 'documentIds']:
            self.assertEqual(migrated[field], old[field])
        status, again = self.request('POST', route, {'ids': [self.identity], 'apply': True})
        self.assertEqual(status, 200); self.assertFalse(again['items'][0]['needsMigration'])
        self.assertEqual(service.get('PERSONAS', self.identity), migrated)
        for pk in ['POSTS', 'ARTICLES', 'PERSONA_FOLLOWS', 'PERSONA_HISTORY']:
            self.assertEqual(service.get(pk, self.identity)['body'], '保持する')
        self.assertEqual(self.request('POST', route, {'ids': [self.identity], 'apply': True}, scope='secondbrain/app')[0], 403)

    def test_s3_failure_and_revision_conflict_leave_original_db_icon(self):
        old = self.legacy_record()
        client = service.services()[1]
        with patch.object(client, 'put_object', side_effect=RuntimeError('failure')):
            self.assertEqual(self.request('POST', '/v1/persona-assets/migrate', {'ids': [self.identity], 'apply': True})[0], 500)
        self.assertEqual(service.get('PERSONAS', self.identity), old)
        from botocore.exceptions import ClientError
        error = ClientError({'Error': {'Code': 'TransactionCanceledException'}}, 'TransactWriteItems')
        with patch.object(service, 'transaction', side_effect=error):
            self.assertEqual(self.request('POST', '/v1/persona-assets/migrate', {'ids': [self.identity], 'apply': True})[0], 409)
        self.assertEqual(service.get('PERSONAS', self.identity), old)

    def test_normal_edit_keeps_s3_icon_and_explicit_backup_removal_clears_it(self):
        old = self.create()
        value = {'name': '改名', 'instructions': '新しい指示', 'topics': '資料', 'enabled': True, 'revision': 1}
        self.assertEqual(self.request('PUT', '/v1/personas/' + self.identity, value)[0], 200)
        self.assertEqual(service.get('PERSONAS', self.identity)['icon'], old['icon'])
        _, backup = self.request('GET', '/v1/persona-settings/export')
        archive = json.loads(backup['personas'][0]['archive']); archive['persona'].pop('iconData'); archive['persona'].pop('iconMIMEType')
        backup['personas'][0]['archive'] = json.dumps(archive)
        _, preview = self.request('POST', '/v1/persona-settings/preview', {'backup': backup})
        status, _ = self.request('POST', '/v1/persona-settings/restore', {'backup': backup, 'confirmation': {'digest': preview['digest'], 'revisions': preview['revisions']}})
        self.assertEqual(status, 200); self.assertNotIn('icon', service.get('PERSONAS', self.identity))

    def test_compact_admin_list_is_compatible_before_migration_and_get_does_not_write(self):
        old = self.legacy_record()
        status, rows = self.request('GET', '/v1/personas', params={'assets': '1'})
        self.assertEqual(status, 200); self.assertNotIn('iconData', rows['items'][0]); self.assertIn('icon', rows['items'][0])
        self.assertEqual(service.get('PERSONAS', self.identity), old)
        status, image = self.request('GET', '/v1/personas/' + self.identity, params={'icon': rows['items'][0]['icon']['sha256']})
        self.assertEqual(status, 200); self.assertEqual(base64.b64decode(image['jpeg']), self.jpeg)
        self.assertEqual(boto3.client('s3').list_objects_v2(Bucket='persona-sync-icons')['KeyCount'], 0)

    def test_same_uuid_recreated_at_same_revision_changes_sync_token(self):
        old = self.create()
        _, before = self.request('GET', '/v1/app/personas', params={'sync': '1'}, scope='secondbrain/app')
        self.table.put_item(Item={**old, 'name': '同じUUIDの再登録', 'revision': 1})
        _, after = self.request('GET', '/v1/app/personas', params={'sync': '1'}, scope='secondbrain/app')
        self.assertEqual(before['items'][0]['revision'], after['items'][0]['revision'])
        self.assertNotEqual(before['items'][0]['syncToken'], after['items'][0]['syncToken'])

    def test_batch_get_retries_unprocessed_items_without_returning_partial_success(self):
        self.create()
        with patch('boto3.resource') as resource:
            resource.return_value.batch_get_item.return_value = {'Responses': {}, 'UnprocessedKeys': {'persona-sync-test': {'Keys': []}}}
            status, value = self.request('GET', '/v1/app/personas', params={'ids': self.identity}, scope='secondbrain/app')
            self.assertEqual(status, 400)
            self.assertNotIn('items', value)
            resource.return_value.batch_get_item.assert_called_once()

    def test_existing_identical_s3_object_is_reused_without_new_version(self):
        item = self.create()
        client = service.services()[1]
        inline = {**item, 'archive': self.config()['archive']}
        with patch.object(client, 'put_object', wraps=client.put_object) as put:
            rewritten = persona_assets.externalize(service, inline)
            self.assertEqual(rewritten['icon'], item['icon'])
            put.assert_not_called()

    def test_unrecognized_legacy_image_is_not_removed_by_compact_sync(self):
        value = self.config()
        archive = json.loads(value['archive'])
        archive['persona']['iconMIMEType'] = 'image/png'
        value['archive'] = json.dumps(archive)
        status, _ = self.request('PUT', '/v1/personas/' + self.identity, value)
        self.assertEqual(status, 200)
        saved = service.get('PERSONAS', self.identity)
        self.assertEqual(json.loads(saved['archive'])['persona'], archive['persona'])
        status, batch = self.request('GET', '/v1/app/personas', params={'ids': self.identity}, scope='secondbrain/app')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(batch['items'][0]['archive'])['persona'], archive['persona'])
        self.assertIsNone(batch['items'][0]['icon'])
