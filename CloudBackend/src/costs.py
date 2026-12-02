"""所有者向けのAWS当月費用。外部AI請求は含めず、明示的な取得時だけ更新する。"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import boto3
from botocore.config import Config


def fetch(account, now):
    today = now.astimezone(timezone.utc).date()
    response = boto3.client('ce', region_name='us-east-1', config=Config(
        connect_timeout=3, read_timeout=8, retries={'max_attempts': 0})).get_cost_and_usage(
        TimePeriod={'Start': today.replace(day=1).isoformat(), 'End': (today + timedelta(days=1)).isoformat()},
        Granularity='DAILY', Metrics=['UnblendedCost'],
        Filter={'Dimensions': {'Key': 'LINKED_ACCOUNT', 'Values': [account]}},
        GroupBy=[{'Type': 'DIMENSION', 'Key': 'SERVICE'}])
    if response.get('NextPageToken'):
        raise ValueError('費用の内訳が取得上限を超えました')
    groups = [g for period in response.get('ResultsByTime', []) for g in period.get('Groups', [])]
    if any(g['Metrics']['UnblendedCost']['Unit'] != 'USD' for g in groups):
        raise ValueError('費用の通貨を確認できません')
    totals = {}
    for g in groups:
        name = g['Keys'][0]
        totals[name] = totals.get(name, Decimal(0)) + Decimal(g['Metrics']['UnblendedCost']['Amount'])
    values = [{'name': name, 'amount': str(amount)} for name, amount in totals.items()]
    daily = [{'date': p['TimePeriod']['Start'], 'estimated': p.get('Estimated', True),
        'services': [{'name': g['Keys'][0], 'amount': g['Metrics']['UnblendedCost']['Amount']}
                     for g in p.get('Groups', [])]} for p in response.get('ResultsByTime', []) if p.get('TimePeriod')]
    return {'state': 'ok', 'currency': 'USD', 'month': today.strftime('%Y-%m'),
            'periodStart': today.replace(day=1).isoformat(), 'periodEndExclusive': (today + timedelta(days=1)).isoformat(),
            'amount': str(sum((Decimal(v['amount']) for v in values), Decimal(0))),
            'services': sorted(values, key=lambda v: Decimal(v['amount']), reverse=True),
            'daily': daily, 'dailyTimezone': 'UTC',
            'estimated': any(p.get('Estimated', True) for p in response.get('ResultsByTime', [])),
            'scope': 'awsAccount', 'checkedAt': now.isoformat()}


def snapshot(table, account, now=None, refresh=False):
    now = now or datetime.now(timezone.utc)
    epoch = int(now.timestamp())
    old = table.get_item(Key={'pk': 'SYSTEM', 'sk': 'COST_SNAPSHOT'}, ConsistentRead=True).get('Item', {})
    cached = {k: v for k, v in old.items() if k not in ('pk', 'sk', 'nextCheckEpoch')}
    if not refresh or int(old.get('nextCheckEpoch', 0)) > epoch:
        return cached or {'state': 'notFetched', 'scope': 'awsAccount'}
    # 同時に画面を開いても有料のCE呼び出しを重ねない。失敗時も1時間待つ。
    try:
        table.update_item(Key={'pk': 'SYSTEM', 'sk': 'COST_SNAPSHOT'},
            UpdateExpression='SET nextCheckEpoch = :next',
            ConditionExpression='attribute_not_exists(nextCheckEpoch) OR nextCheckEpoch <= :now',
            ExpressionAttributeValues={':next': epoch + 3600, ':now': epoch})
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        return {k: v for k, v in old.items() if k not in ('pk', 'sk', 'nextCheckEpoch')} or {'state': 'loading', 'scope': 'awsAccount'}
    try:
        value = fetch(account, now)
        next_check = epoch + 86400
    except Exception as exc:
        code = getattr(exc, 'response', {}).get('Error', {}).get('Code', '')
        value = {k: v for k, v in old.items() if k not in ('pk', 'sk', 'nextCheckEpoch')}
        value.update(state='unavailable', scope='awsAccount', errorCode=code if code in (
            'AccessDeniedException', 'DataUnavailableException', 'OptInRequiredException') else 'unavailable',
            lastAttemptAt=now.isoformat())
        next_check = epoch + 3600
    table.put_item(Item={'pk': 'SYSTEM', 'sk': 'COST_SNAPSHOT', **value, 'nextCheckEpoch': next_check})
    return value
