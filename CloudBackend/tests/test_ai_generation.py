"""診断の保存・秘密情報の非保存・二重課金防止と生成形式の回帰。"""
import io
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import service
import domain
import ai_generation as ai


class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        table = SimpleNamespace(put_item=lambda Item: self.rows.append(dict(Item)))
        self.transport = Mock()
        self.calls = []
        def call(kind, model, action):
            self.calls.append((kind, model))
            return action()
        self.s = SimpleNamespace(_generation_budget=SimpleNamespace(owner='2026-11-22-109', call=call),
            _request_openai_response=self.transport, services=lambda: (table,), monthly_budget=service.monthly_budget)
        self.payload = {'model': 'test', 'max_output_tokens': 4096, 'input': 'PRIVATE_PROMPT', 'tools': [{'type': 'web_search'}]}
        self.quiet = patch('builtins.print'); self.quiet.start(); self.addCleanup(self.quiet.stop)

    def result(self, **kw):
        return {'status': 'completed', 'usage': {'input_tokens': 100, 'output_tokens': 4096, 'total_tokens': 4196,
            'output_tokens_details': {'reasoning_tokens': 3800}, 'input_tokens_details': {'cached_tokens': 10}}, **kw}

    def test_image_selection_uses_separate_diagnostics_and_existing_budget(self):
        self.transport.return_value = self.result(output=[])
        ai.request(self.s, {**self.payload, 'tools': [], 'text': {'format': {'name': 'article_images'}}}, 25)
        self.assertEqual(self.rows[-1]['stage'], 'image_selection')
        self.assertEqual(self.calls, [('image_selection', 'test')])
        self.assertEqual(self.rows[-1]['input_tokens'], 100)

    def test_incomplete_search_retries_once_with_double_limit_and_keeps_private_text_out(self):
        self.transport.return_value = self.result(status='incomplete', incomplete_details={'reason': 'max_output_tokens'},
            output=[{'text': 'PRIVATE_OUTPUT'}], error={'message': 'PRIVATE_ERROR'})
        with self.assertRaisesRegex(domain.Invalid, 'ai_output_limit'):
            ai.request(self.s, self.payload, 45)
        row = self.rows[-1]
        self.assertEqual((row['stage'], row['outcome'], row['httpStatus']), ('search', 'failed', 200))
        self.assertEqual((row['output_tokens'], row['reasoning_tokens'], row['incompleteReason']), (4096, 3800, 'max_output_tokens'))
        self.assertEqual(row['maxOutputTokens'], 8192)
        self.assertEqual(row['initialMaxOutputTokens'], 4096)
        self.assertEqual(row['attempt'], 2)
        self.assertEqual(row['failureSource'], 'output_limit')
        self.assertEqual(len(self.calls), 2); self.assertEqual(self.transport.call_count, 2)
        self.assertEqual(self.rows[0]['requestId'], row['requestId'])
        self.assertEqual(self.transport.call_args_list[1].args[0]['max_output_tokens'], 8192)
        self.assertEqual(self.payload['max_output_tokens'], 4096)
        self.assertNotIn('PRIVATE', json.dumps(self.rows)); self.assertGreater(row['expiresAt'], 0)

    def test_limit_retry_success_is_budgeted_and_correlated(self):
        self.transport.side_effect = [self.result(status='incomplete', incomplete_details={'reason': 'max_output_tokens'}), self.result()]
        data = ai.request(self.s, self.payload, 45)
        self.assertEqual(data['status'], 'completed')
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.rows[-1]['attempt'], 2)
        self.assertEqual(self.rows[-1]['maxOutputTokens'], 8192)
        self.assertEqual(self.rows[-1]['requestId'], self.rows[0]['requestId'])

    def test_retry_budget_stop_does_not_make_second_provider_call(self):
        count = 0
        def call(kind, model, action):
            nonlocal count
            count += 1
            if count == 2:
                raise service.monthly_budget.BudgetStopped('stopped')
            return action()
        self.s._generation_budget.call = call
        self.transport.return_value = self.result(status='incomplete', incomplete_details={'reason': 'max_output_tokens'})
        with self.assertRaises(service.monthly_budget.BudgetStopped):
            ai.request(self.s, self.payload, 45)
        self.transport.assert_called_once()
        self.assertEqual(self.rows[-1]['errorCode'], 'budget_stopped')

    def test_body_json_validation_updates_same_record_and_preserves_usage(self):
        for raw, code in [('bad PRIVATE', 'ai_invalid_json'), ('[]', 'ai_invalid_shape'),
                           ('{"body":"x","skipReason":"private"}', 'ai_invalid_skip_reason')]:
            with self.subTest(code=code):
                self.transport.return_value = self.result(output=[{'type': 'message', 'content': [{'type': 'output_text', 'text': raw}]}])
                data = ai.request(self.s, {**self.payload, 'tools': []}, 50)
                with self.assertRaisesRegex(domain.Invalid, code):
                    ai.parse_post(data, domain.parse_generated)
                row = self.rows[-1]
                self.assertEqual(row['stage'], 'body'); self.assertEqual(row['errorCode'], code)
                self.assertEqual(row['input_tokens'], 100)
                self.assertEqual(self.rows[-2]['sk'], row['sk'])
                self.assertNotIn('PRIVATE', json.dumps(self.rows))

    def test_timeout_http_and_unknown_usage_are_distinct(self):
        for exc, code, status in [(ai.TransportError('ai_timeout'), 'ai_timeout', None),
                                   (ai.TransportError('ai_http_error', 429), 'ai_http_error', 429)]:
            self.transport.side_effect = exc
            with self.assertRaises(domain.Invalid): ai.request(self.s, self.payload, 45)
            row = self.rows[-1]; self.assertEqual(row['errorCode'], code)
            self.assertEqual(row.get('httpStatus'), status); self.assertFalse(row['usageAvailable'])
            self.assertNotIn('output_tokens', row)

    def test_diagnostic_storage_failure_does_not_retry_or_lose_generation(self):
        self.s.services = Mock(side_effect=RuntimeError('PRIVATE'))
        self.transport.return_value = self.result()
        data = ai.request(self.s, self.payload, 45)
        self.assertEqual(data['status'], 'completed'); self.transport.assert_called_once()

    def test_budget_settlement_failure_retains_received_usage(self):
        def call(kind, model, action):
            action(); raise RuntimeError('PRIVATE')
        self.s._generation_budget.call = call
        self.transport.return_value = self.result()
        with self.assertRaises(RuntimeError): ai.request(self.s, self.payload, 45)
        self.assertEqual(self.rows[-1]['output_tokens'], 4096)
        self.assertEqual(self.rows[-1]['errorCode'], 'internal_error')

    def test_post_schema_and_bounds_keep_skip_and_body_validation(self):
        payload = ai.post_payload('test', '短文', 'x')
        self.assertEqual(payload['max_output_tokens'], 4096)
        self.assertTrue(payload['text']['format']['strict'])
        self.assertEqual(ai.post_payload('test', '400〜1200', 'x')['max_output_tokens'], 6144)
        for body, reason in [('本文', ''), ('', 'no_new_topic')]:
            data = {'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': json.dumps({'body': body, 'skipReason': reason})}]}]}
            self.assertEqual(ai.parse_post(data, domain.parse_generated)[0], body)
        for body in ['https://example.com', 'あ' * 4001]:
            data = {'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': json.dumps({'body': body, 'skipReason': ''})}]}]}
            with self.assertRaises(domain.Invalid): ai.parse_post(data, domain.parse_generated)

    def test_transport_classifies_timeout_connection_http_and_bad_response(self):
        secret = Mock(); secret.get_secret_value.return_value = {'SecretString': 'PRIVATE'}
        for exc, code in [(TimeoutError(), 'ai_timeout'), (URLError(TimeoutError()), 'ai_timeout'),
                          (URLError('PRIVATE'), 'ai_connection_error'),
                          (HTTPError('https://example.com', 429, 'PRIVATE', {}, None), 'ai_http_error')]:
            with patch.object(service, 'services', return_value=(None, None, secret)), patch.dict(service.os.environ, {'SECRET_ARN': 'test'}), patch.object(service, 'urlopen', side_effect=exc):
                with self.assertRaisesRegex(ai.TransportError, code): service._request_openai_response({'model': 'test'})


class PersistenceTests(unittest.TestCase):
    def test_real_dynamodb_serialization_and_job_query_keep_two_stages(self):
        from moto import mock_aws
        import boto3
        import os
        with mock_aws(), patch.dict(os.environ, {'AWS_DEFAULT_REGION': 'ap-northeast-1', 'AWS_ACCESS_KEY_ID': 'test', 'AWS_SECRET_ACCESS_KEY': 'test'}), patch('builtins.print'):
            table = boto3.resource('dynamodb').create_table(TableName='diagnostics', BillingMode='PAY_PER_REQUEST',
                AttributeDefinitions=[{'AttributeName': k, 'AttributeType': 'S'} for k in ('pk', 'sk')],
                KeySchema=[{'AttributeName': 'pk', 'KeyType': 'HASH'}, {'AttributeName': 'sk', 'KeyType': 'RANGE'}])
            responses = [ {'status': 'completed', 'usage': {'input_tokens': 20, 'output_tokens': 30}},
                {'status': 'incomplete', 'incomplete_details': {'reason': 'max_output_tokens'}, 'usage': {'input_tokens': 40, 'output_tokens': 4096, 'output_tokens_details': {'reasoning_tokens': 4000}}}]
            s = SimpleNamespace(_generation_budget=SimpleNamespace(owner='job', call=lambda k, m, f: f()),
                services=lambda: (table,), monthly_budget=service.monthly_budget,
                _request_openai_response=Mock(side_effect=responses + [responses[-1]]))
            ai.request(s, {'model': 'test', 'max_output_tokens': 4096, 'tools': [{'type': 'web_search'}]}, 45)
            with self.assertRaisesRegex(domain.Invalid, 'ai_output_limit'):
                ai.request(s, {'model': 'test', 'max_output_tokens': 4096}, 50)
            rows = table.query(KeyConditionExpression='pk = :p', ExpressionAttributeValues={':p': 'AI_DIAGNOSTICS#job'})['Items']
            self.assertEqual(len(rows), 3)
            self.assertEqual([(r['stage'], r['outcome']) for r in rows], [('search', 'completed'), ('body', 'failed'), ('body', 'failed')])
            self.assertEqual(rows[-1]['reasoning_tokens'], 4000)
