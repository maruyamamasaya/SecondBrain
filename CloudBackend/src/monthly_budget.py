"""月次の概算予算。全Worker共通leaseと各外部呼出直前の確認で次の課金を止める。"""
import uuid
from decimal import Decimal, InvalidOperation
from domain import Invalid, JST
import token_pricing
import usage_dashboard

DEFAULT = {'enabled': False, 'limitUsd': '10.00', 'warningPercent': 80, 'revision': 0}


class BudgetStopped(Invalid):
    pass


def now(s):
    return s.datetime.now(s.timezone.utc)


def month(s):
    return now(s).astimezone(JST).strftime('%Y-%m')


def config(s):
    return {**DEFAULT, **(s.get('SYSTEM', 'MONTHLY_BUDGET') or {})}


def validate(value):
    if type(value.get('enabled')) is not bool:
        raise Invalid('予算制限のオン・オフを指定してください')
    raw = value.get('limitUsd')
    if not isinstance(raw, str) or len(raw) > 12:
        raise Invalid('予算はUSDで0.01〜100000.00、小数2桁以内で指定してください')
    try:
        amount = Decimal(raw)
        if not amount.is_finite() or not Decimal('0.01') <= amount <= Decimal('100000') or amount != amount.quantize(Decimal('0.01')):
            raise ValueError()
    except (InvalidOperation, ValueError):
        raise Invalid('予算はUSDで0.01〜100000.00、小数2桁以内で指定してください') from None
    percent = value.get('warningPercent')
    if type(percent) is not int or not 50 <= percent <= 99:
        raise Invalid('警告は予算の50〜99%で指定してください')
    return {'enabled': value['enabled'], 'limitUsd': format(amount, '.2f'), 'warningPercent': percent}


def seed(s):
    # 未導入の過去成果物だけを一度取り込む。計測済み成果物は月またぎも二重加算しない。
    view = usage_dashboard.summary(s, 'month', now(s), budget_seed=True)
    return {'pk': 'MONTHLY_SPEND', 'sk': month(s), 'spentNanoUsd': sum(r['estimate']['nanoUsd'] for r in view['items']),
            'baselineUnpriced': sum(r['estimate']['unpriced'] for r in view['items']),
            'baselineIncomplete': any(c['truncated'] for c in view['coverage']) or view['imageLookupsTruncated'],
            'unknownCalls': 0, 'revision': 0, 'updatedAt': s.stamp()}


def view(s, setting=None):
    setting = setting or config(s)
    ledger = s.get('MONTHLY_SPEND', month(s)) or seed(s)
    amount = int(ledger['spentNanoUsd'])
    limit = int(Decimal(setting['limitUsd']) * 1_000_000_000)
    reason = None
    if setting['enabled']:
        if ledger.get('baselineIncomplete'):
            reason = 'monthly_budget_incomplete'
        elif ledger.get('pendingId') or ledger.get('unknownCalls'):
            reason = 'monthly_budget_unconfirmed'
        elif amount >= limit:
            reason = 'monthly_budget_reached'
    return {'settings': {k: setting[k] for k in DEFAULT}, 'configured': setting['revision'] > 0,
            'month': month(s), 'spentNanoUsd': amount, 'limitNanoUsd': limit,
            'warning': setting['enabled'] and amount * 100 >= limit * setting['warningPercent'],
            'stopped': bool(reason), 'reason': reason, 'baselineUnpriced': int(ledger.get('baselineUnpriced', 0)),
            'unknownCalls': int(ledger.get('unknownCalls', 0)), 'pending': bool(ledger.get('pendingId')),
            'checkedAt': s.stamp(), 'ledgerUpdatedAt': ledger.get('updatedAt')}


def route(s, method, event):
    if method == 'GET':
        return view(s)
    if method == 'PUT':
        value = s.body(event)
        saved = s.save_versioned('SYSTEM', 'MONTHLY_BUDGET', validate(value), s.revision(value))
        s.audit('monthly-budget.updated', '月額予算 ' + saved['limitUsd'] + ' USD / ' + ('ON' if saved['enabled'] else 'OFF'))
        return view(s, saved)
    raise Invalid('対応していないAPIです')


class Tracker:
    def __init__(self, s, owner):
        self.s, self.owner = s, owner

    def initialise(self):
        s = self.s
        ledger = s.get('MONTHLY_SPEND', month(s))
        if ledger:
            return ledger
        value = seed(s)
        try:
            s.services()[0].put_item(Item=value, ConditionExpression='attribute_not_exists(pk)')
            return value
        except Exception as exc:
            if getattr(exc, 'response', {}).get('Error', {}).get('Code') == 'ConditionalCheckFailedException':
                return s.get('MONTHLY_SPEND', month(s))
            raise

    def check(self, kind=None, model=None):
        self.initialise()
        state = view(self.s)
        if state['stopped']:
            raise BudgetStopped(state['reason'])
        if state['settings']['enabled'] and model and ((kind == 'images' and model != token_pricing.IMAGE_MODEL) or (kind != 'images' and model not in token_pricing.RATES)):
            raise BudgetStopped('monthly_budget_unknown_model')
        return state

    def reserve(self, kind, model):
        s = self.s
        state = self.check(kind, model)
        setting = config(s)
        # 設定を読み直し、保存と予約の競合時は条件付きtransactionで停止する。
        if setting['revision'] != state['settings']['revision']:
            raise BudgetStopped('monthly_budget_changed')
        key = month(s)
        ledger = s.get('MONTHLY_SPEND', key)
        if key != state['month'] or ledger is None:
            raise BudgetStopped('monthly_budget_changed')
        ticket = {'month': key, 'id': str(uuid.uuid4()), 'kind': kind, 'model': model}
        pending = bool(ledger.get('pendingId'))
        # OFFで再開した場合も、前回の不明料金を消さずに残す。
        update = {'Key': {'pk': 'MONTHLY_SPEND', 'sk': key},
                  'UpdateExpression': 'SET pendingId = :id, pendingKind = :kind, pendingAt = :at, revision = :next ADD unknownCalls :unknown',
                  'ConditionExpression': 'revision = :previous',
                  'ExpressionAttributeValues': {':id': ticket['id'], ':kind': kind, ':at': s.stamp(), ':next': int(ledger['revision'])+1,
                    ':previous': ledger['revision'], ':unknown': int(pending)}}
        if setting['enabled']:
            update['ConditionExpression'] += ' AND spentNanoUsd < :limit AND unknownCalls = :zero AND attribute_not_exists(pendingId) AND baselineIncomplete = :no'
            update['ExpressionAttributeValues'].update({':limit': state['limitNanoUsd'], ':zero': 0, ':no': False})
        cfg_condition = {'Key': {'pk': 'SYSTEM', 'sk': 'MONTHLY_BUDGET'},
                         'ConditionExpression': 'revision = :r' if setting['revision'] else 'attribute_not_exists(pk)',
                         **({'ExpressionAttributeValues': {':r': setting['revision']}} if setting['revision'] else {})}
        try:
            s.transaction([{'Update': update}, {'ConditionCheck': cfg_condition}, {'ConditionCheck': {
                'Key': {'pk': 'SYSTEM', 'sk': 'WORKER_LEASE'}, 'ConditionExpression': 'leaseOwner = :o AND leaseUntil > :now',
                'ExpressionAttributeValues': {':o': self.owner, ':now': int(now(s).timestamp())}}}])
        except Exception as exc:
            raise BudgetStopped('monthly_budget_changed') from exc
        return ticket

    def settle(self, ticket, result=None):
        s = self.s
        cost = token_pricing.empty()
        if result is None:
            cost['unpriced'] = 1
        elif ticket['kind'] == 'images':
            token_pricing.image(cost, {'model': ticket['model'], 'usage': getattr(result, 'usage', {})})
        else:
            usage = result.get('usage') or {}
            token_pricing.add(cost, ticket['model'], usage, usage_dashboard.tokens(usage))
            if ticket['kind'] == 'search':
                web = (result.get('tool_usage') or {}).get('web_search') or {}
                token_pricing.web_search(cost, {'web_search_requests': web.get('num_requests')})
        # pendingId条件で二重精算を拒否。書込失敗時はpendingを残し、ON時の次の呼出を止める。
        s.services()[0].update_item(Key={'pk': 'MONTHLY_SPEND', 'sk': ticket['month']},
            UpdateExpression='SET updatedAt = :at REMOVE pendingId, pendingKind, pendingAt ADD spentNanoUsd :cost, unknownCalls :unknown, revision :one',
            ConditionExpression='pendingId = :id', ExpressionAttributeValues={':at': s.stamp(), ':cost': cost['nanoUsd'],
                ':unknown': int(bool(cost['unpriced'])), ':one': 1, ':id': ticket['id']})

    def call(self, kind, model, action):
        ticket = self.reserve(kind, model)
        try:
            result = action()
        except Exception:
            self.settle(ticket)
            raise
        self.settle(ticket, result)
        return result
