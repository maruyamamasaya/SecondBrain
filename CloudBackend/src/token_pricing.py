"""確認済みStandard単価によるトークン分の概算。請求額・過去適用単価ではない。"""
from decimal import Decimal

CHECKED_AT = '2026-11-20'
SOURCE = 'https://developers.openai.com/api/docs/pricing'
# USD / 1M tokens。モデルの類似名や日付付きIDからの推測はしない。
RATES = {
    'gpt-5.6-luna': ('0.20', '0.02', '1.20'),
    'gpt-5.6-terra': ('2.00', '0.20', '12.00'),
}


def empty():
    return {'nanoUsd': 0, 'priced': 0, 'unpriced': 0, 'cacheAssumed': 0, 'models': {}}


def add(estimate, model, usage, pair):
    model = model if isinstance(model, str) and model else '未記録'
    row = estimate['models'].setdefault(model, {'model': model, 'calls': 0, 'inputTokens': 0,
        'outputTokens': 0, 'cachedInputTokens': 0, 'nanoUsd': 0, 'priced': 0, 'unpriced': 0, 'cacheAssumed': 0})
    row['calls'] += 1
    if pair is not None:
        row['inputTokens'] += pair[0]
        row['outputTokens'] += pair[1]
    details = usage.get('input_tokens_details') if isinstance(usage, dict) else None
    cached = details.get('cached_tokens') if isinstance(details, dict) else None
    assumed = cached is None
    if assumed:
        cached = 0
    valid_cache = not isinstance(cached, bool) and isinstance(cached, (int, Decimal)) and cached >= 0 and int(cached) == cached
    if pair is None or model not in RATES or not valid_cache or cached > pair[0]:
        estimate['unpriced'] += 1
        row['unpriced'] += 1
        return
    cached = int(cached)
    rates = [Decimal(v) * 1000 for v in RATES[model]]  # nanoUSD / token
    # 272K超はリクエスト単位で入力2倍・出力1.5倍（集計後に適用しない）。
    long = pair[0] > 272_000
    cost = int(((pair[0]-cached)*rates[0] + cached*rates[1]) * (2 if long else 1)
               + pair[1]*rates[2]*(Decimal('1.5') if long else 1))
    row['cachedInputTokens'] += cached
    for entry in (estimate, row):
        entry['nanoUsd'] += cost
        entry['priced'] += 1
        entry['cacheAssumed'] += int(assumed)


def finish(estimate):
    estimate['models'] = sorted(estimate['models'].values(), key=lambda r: r['model'])
    return estimate


def metadata():
    return {'currency': 'USD', 'checkedAt': CHECKED_AT, 'source': SOURCE, 'tier': 'Standard',
            'imageModel': IMAGE_MODEL, 'imageRates': IMAGE_RATES, 'webSearchPer1000': '10.00',
            'rates': [{'model': model, 'input': rate[0], 'cachedInput': rate[1], 'output': rate[2]}
                      for model, rate in RATES.items()]}


IMAGE_MODEL = 'gpt-image-2.6-flare'
IMAGE_RATES = {'textInput': '5.00', 'cachedTextInput': '1.25', 'imageInput': '8.00', 'cachedImageInput': '2.00', 'imageOutput': '30.00'}
WEB_SEARCH_NANO_USD = 10_000_000  # $10 / 1000 billable requests


def nonnegative(value):
    return not isinstance(value, bool) and isinstance(value, (int, Decimal)) and value >= 0 and int(value) == value


def image(estimate, generation):
    """一括生成のusageを1回だけ加算。画像枚数を乗算しない。"""
    generation = generation if isinstance(generation, dict) else {}
    model = generation.get('model') or '画像モデル未記録'
    usage = generation.get('usage') or {}
    row = {'model': model, 'calls': 1, 'inputTokens': 0, 'outputTokens': 0, 'cachedInputTokens': 0,
           'nanoUsd': 0, 'priced': 0, 'unpriced': 1, 'cacheAssumed': 0}
    estimate['models'][model] = row
    estimate['legacyAssumed'] = int(bool(generation.get('legacyAssumed')))
    try:
        i, o = usage['input_tokens'], usage['output_tokens']
        details = usage['input_tokens_details']
        text, picture = details['text_tokens'], details['image_tokens']
        if model != IMAGE_MODEL or not all(nonnegative(v) for v in (i, o, text, picture)) or text + picture != i:
            raise ValueError()
        # JPEG画像APIの出力内訳があれば画像のみであることを検証する。
        output = usage.get('output_tokens_details')
        if output is not None and (not isinstance(output, dict) or output.get('image_tokens') != o or output.get('text_tokens', 0) != 0):
            raise ValueError()
        cached = usage.get('cached_tokens')
        cached_details = usage.get('cached_tokens_details')
        assumed = cached is None and cached_details is None
        if cached is not None and not nonnegative(cached):
            raise ValueError()
        if assumed or (cached == 0 and cached_details is None):
            ct, ci = 0, 0
        else:
            ct, ci = cached_details['cached_text_tokens'], cached_details['cached_image_tokens']
            if cached is not None and (not nonnegative(cached) or ct + ci != cached):
                raise ValueError()
        if not all(nonnegative(v) for v in (ct, ci)) or ct > text or ci > picture:
            raise ValueError()
        rates = {k: Decimal(v) * 1000 for k, v in IMAGE_RATES.items()}
        amount = int((text-ct)*rates['textInput'] + ct*rates['cachedTextInput'] + (picture-ci)*rates['imageInput'] + ci*rates['cachedImageInput'] + o*rates['imageOutput'])
        row.update(inputTokens=int(i), outputTokens=int(o), cachedInputTokens=int(ct+ci), nanoUsd=amount, priced=1, unpriced=0, cacheAssumed=int(assumed))
        estimate.update(nanoUsd=amount, priced=1, unpriced=0, cacheAssumed=int(assumed))
    except (KeyError, TypeError, ValueError, AttributeError):
        estimate['unpriced'] += 1


def web_search(estimate, search):
    # tool_usageの請求対象回数だけを利用。outputのopen/searchイベント数や出典数から推測しない。
    count = search.get('web_search_requests') if isinstance(search, dict) else None
    known = nonnegative(count)
    amount = int(count) * WEB_SEARCH_NANO_USD if known else 0
    estimate['nanoUsd'] += amount
    estimate['priced' if known else 'unpriced'] += 1
    estimate['toolRequests'] = estimate.get('toolRequests', 0) + (int(count) if known else 0)
    estimate['toolNanoUsd'] = estimate.get('toolNanoUsd', 0) + amount
    estimate['toolUnpriced'] = estimate.get('toolUnpriced', 0) + int(not known)
    row = estimate['models'].setdefault('Web検索ツール', {'model': 'Web検索ツール', 'calls': 0,
        'inputTokens': 0, 'outputTokens': 0, 'cachedInputTokens': 0, 'nanoUsd': 0,
        'priced': 0, 'unpriced': 0, 'cacheAssumed': 0})
    row['calls'] += int(count) if known else 0
    row['nanoUsd'] += amount
    row['priced' if known else 'unpriced'] += 1


def combine(parts):
    result = empty()
    for estimate in parts:
        for key in ('nanoUsd', 'priced', 'unpriced', 'cacheAssumed'):
            result[key] += estimate[key]
        for model, row in estimate['models'].items():
            combined = result['models'].setdefault(model, {'model': model, **{k: 0 for k in row if k != 'model'}})
            for key in row:
                if key != 'model': combined[key] += row[key]
    return result
