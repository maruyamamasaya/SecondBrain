import os
import sys
import unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'infra'))
import boto3
from moto import mock_aws
import costs
from template import template


@mock_aws
class CostTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, AWS_DEFAULT_REGION='ap-northeast-1', AWS_ACCESS_KEY_ID='testing', AWS_SECRET_ACCESS_KEY='testing')
        self.env.start()
        self.table = boto3.resource('dynamodb').create_table(TableName='cost-test', BillingMode='PAY_PER_REQUEST',
            AttributeDefinitions=[{'AttributeName': x, 'AttributeType': 'S'} for x in ('pk', 'sk')],
            KeySchema=[{'AttributeName': 'pk', 'KeyType': 'HASH'}, {'AttributeName': 'sk', 'KeyType': 'RANGE'}])
        self.now = datetime(2026, 11, 19, 12, tzinfo=timezone.utc)

    def tearDown(self): self.env.stop()

    def test_explicit_refresh_shared_cache_and_cooldown(self):
        with patch.object(costs, 'fetch', return_value={'state': 'ok', 'amount': '1.23', 'scope': 'awsAccount'}) as fetch:
            self.assertEqual(costs.snapshot(self.table, '000000000000', self.now, refresh=True)['amount'], '1.23')
            costs.snapshot(self.table, '000000000000', self.now + timedelta(hours=23), refresh=True)
            self.assertEqual(fetch.call_count, 1)
            costs.snapshot(self.table, '000000000000', self.now + timedelta(days=1), refresh=True)
            self.assertEqual(fetch.call_count, 2)

    def test_passive_read_never_fetches_even_if_empty_or_old(self):
        with patch.object(costs, 'fetch') as fetch:
            self.assertEqual(costs.snapshot(self.table, '000000000000', self.now)['state'], 'notFetched')
            self.table.put_item(Item={'pk': 'SYSTEM', 'sk': 'COST_SNAPSHOT', 'state': 'ok', 'amount': '2', 'checkedAt': 'old', 'nextCheckEpoch': 0})
            self.assertEqual(costs.snapshot(self.table, '000000000000', self.now + timedelta(days=40))['checkedAt'], 'old')
            fetch.assert_not_called()

    def test_failure_preserves_old_amount_but_marks_unavailable_and_throttles_retry(self):
        self.table.put_item(Item={'pk': 'SYSTEM', 'sk': 'COST_SNAPSHOT', 'state': 'ok', 'amount': '2', 'checkedAt': 'old'})
        with patch.object(costs, 'fetch', side_effect=RuntimeError('secret error text')) as fetch:
            value = costs.snapshot(self.table, '000000000000', self.now, refresh=True)
            self.assertEqual(value['state'], 'unavailable')
            self.assertEqual(value['checkedAt'], 'old')
            self.assertNotIn('secret error text', str(value))
            costs.snapshot(self.table, '000000000000', self.now + timedelta(minutes=10), refresh=True)
            self.assertEqual(fetch.call_count, 1)

    def test_billing_scope_month_boundary_decimal_and_pagination(self):
        client = Mock()
        client.get_cost_and_usage.return_value = {'ResultsByTime': [{'Estimated': True, 'Groups': [
            {'Keys': ['AWS Lambda'], 'Metrics': {'UnblendedCost': {'Amount': '0.1', 'Unit': 'USD'}}},
            {'Keys': ['Amazon S3'], 'Metrics': {'UnblendedCost': {'Amount': '0.2', 'Unit': 'USD'}}}]}]}
        with patch.object(costs.boto3, 'client', return_value=client):
            value = costs.fetch('000000000000', datetime(2026, 12, 31, tzinfo=timezone.utc))
            self.assertEqual(value['amount'], '0.3')
            request = client.get_cost_and_usage.call_args.kwargs
            self.assertEqual(request['TimePeriod'], {'Start': '2026-12-01', 'End': '2027-01-01'})
            self.assertEqual(request['Filter']['Dimensions']['Values'], ['000000000000'])
            client.get_cost_and_usage.return_value['NextPageToken'] = 'more'
            with self.assertRaises(ValueError): costs.fetch('000000000000', self.now)

    def test_auth_lifetimes_and_only_api_has_billing_read(self):
        r = template()['Resources']
        self.assertEqual(r['Client']['Properties']['RefreshTokenValidity'], 30)
        self.assertEqual(r['AppClient']['Properties']['RefreshTokenValidity'], 365)
        self.assertEqual(r['Client']['Properties']['AccessTokenValidity'], 15)
        self.assertIn('ce:GetCostAndUsage', str(r['ApiFunctionRole']))
        self.assertNotIn('ce:GetCostAndUsage', str(r['WorkerRole']))
        self.assertEqual(r['Worker']['Properties']['Code']['S3Key'], {'Ref': 'CodeKey'})
        self.assertEqual(r['ApiFunction']['Properties']['Code']['S3Key']['Fn::If'][1], {'Ref': 'ApiCodeKey'})

    def test_daily_services_keep_dates_and_sum_month_without_extra_calls(self):
        client = Mock()
        client.get_cost_and_usage.return_value = {'ResultsByTime': [
            {'TimePeriod': {'Start': day}, 'Groups': [{'Keys':['Amazon S3'],
                'Metrics': {'UnblendedCost': {'Amount': amount, 'Unit':'USD'}}}]}
            for day, amount in [('2026-11-21','8.2'),('2026-11-22','1.1')]]}
        with patch.object(costs.boto3, 'client', return_value=client):
            value = costs.fetch('000000000000', self.now)
        self.assertEqual(value['amount'], '9.3')
        self.assertEqual(value['services'][0]['amount'], '9.3')
        self.assertEqual(value['daily'][0]['services'][0]['amount'], '8.2')
        self.assertEqual(value['dailyTimezone'], 'UTC')
        self.assertEqual(client.get_cost_and_usage.call_count, 1)
        self.assertEqual(client.get_cost_and_usage.call_args.kwargs['Granularity'], 'DAILY')
