import os
import sys
import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import operational_logs


class LogTests(unittest.TestCase):
    def test_snapshot_is_bounded_and_excludes_content_and_secrets(self):
        svc = Mock(); svc.services.return_value = (Mock(), Mock(), Mock())
        svc.query.return_value = ([{'id': 'job', 'state': 'failed', 'errorCode': 'ClientError',
            'createdAt': '2026-11-23', 'body': 'secret', 'prompt': 'secret', 'token': 'secret'}], {'sk':'more'})
        with patch('costs.snapshot', return_value={'state':'notFetched'}) as cost:
            value = operational_logs.collect(svc)
        self.assertEqual(svc.query.call_count, 5)
        self.assertTrue(value['historyTruncated'])
        self.assertNotIn('secret', json.dumps(value))
        self.assertNotIn('refresh', cost.call_args.kwargs)

    def test_s3_save_uses_private_document_path_and_returns_same_json(self):
        svc = Mock(); s3 = Mock(); svc.services.return_value = (Mock(), s3, Mock())
        with patch.object(operational_logs, 'collect', return_value={'version':1}), patch.dict(os.environ, DOCUMENT_BUCKET='private'):
            self.assertEqual(operational_logs.save(svc), {'version':1})
        args = s3.put_object.call_args.kwargs
        self.assertEqual(args['Key'], 'documents/operations/latest.json')
        self.assertNotIn('ACL', args)
        self.assertEqual(args['CacheControl'], 'no-store')

