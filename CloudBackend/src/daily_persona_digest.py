"""ISS-022: 公開済み投稿の投影だけを受け取る純粋集計。送信・DB・AI呼出しなし。"""
from datetime import date, datetime, time, timedelta, timezone
import hashlib
import json
import re

JST = timezone(timedelta(hours=9))


def day_window(day):
    start = datetime.combine(date.fromisoformat(day), time.min, JST)
    return start, start + timedelta(days=1)


def short_public_text(value, limit):
    # 公開表示用に選別された文字列だけを受け取る。本文からの抜粋は禁止。
    if not isinstance(value, str):
        return None
    value = ' '.join(value.split())
    if not value or re.search(r'https?://|file:|[/\\\\]|@[A-Za-z0-9]', value):
        return None
    return value[:limit]


def build(day, personas, posts, complete_persona_ids):
    """入力契約: postsは保存確定・公開区分を明示した投影。完全取得は別に指定。"""
    start, end = day_window(day)
    counts = {p['id']: 0 for p in personas}
    complete = set(complete_persona_ids)
    candidates, seen_ids = [], set()
    for post in posts:
        actor = post.get('personaId')
        if actor not in counts or post.get('committed') is not True or post.get('public') is not True:
            continue
        if post.get('kind') != 'post' or post.get('testRun') or post.get('deleted'):
            continue
        try:
            created = datetime.fromisoformat(post['createdAt'].replace('Z', '+00:00'))
            if created.tzinfo is None:
                raise ValueError('timezone required')
        except (ValueError, KeyError, TypeError, AttributeError):
            complete.discard(actor)
            continue
        if not start <= created < end:
            continue
        identity = post.get('id')
        if not isinstance(identity, str) or not identity:
            complete.discard(actor)
            continue
        if identity in seen_ids:
            continue
        seen_ids.add(identity)
        counts[actor] += 1
        title = short_public_text(post.get('publicTitle'), 80)
        description = short_public_text(post.get('publicDescription'), 120)
        if title and description:
            candidates.append((created, identity, title, description))
    # 追加AI評価はしない。新しいものを優先し、同じ公開見出し・説明を除く。
    picks, seen_text = [], set()
    for _, _, title, description in sorted(candidates, reverse=True):
        key = title.casefold()
        if key in seen_text:
            continue
        seen_text.add(key)
        picks.append({'title': title, 'description': description})
        if len(picks) == 3:
            break
    return {'day': day, 'timezone': 'Asia/Tokyo',
            'personas': [{'name': p['name'], 'count': counts[p['id']] if p['id'] in complete else None} for p in personas],
            'recommendations': picks}


def render(digest):
    lines = [f"{digest['day']}（日本時間）の日次集計", '', 'ペルソナ別の確定投稿数']
    for p in digest['personas']:
        label = f"{p['count']}件" if p['count'] is not None else '未取得（取得未完了を含む）'
        lines.append(f"・{p['name']}：{label}")
        if 'lastPostStatus' in p:
            last = p.get('lastConfirmedPostAt') or ('記録なし' if p['lastPostStatus'] == 'none' else '未取得')
            operation = {'paused':'設定上の休止', 'not_followed':'フォロー対象外', 'enabled':'設定上は有効（稼働成功は未確認）'}.get(p.get('operationStatus'), '設定未取得')
            lines.append(f"  最終確定投稿（対象日末まで）：{last} ／ 現在：{operation}")
    lines += ['', 'おすすめ（公開済みの見出し・説明がある投稿から、新着順）']
    for p in digest['recommendations']:
        lines.append(f"・{p['title']} — {p['description']}")
    if not digest['recommendations']:
        lines.append('対象なし（公開見出し・説明が未取得の場合を含む）')
    if len(digest['recommendations']) < 3:
        lines.append(f"おすすめは{len(digest['recommendations'])}件（3件まであと{3-len(digest['recommendations'])}件不足）。本文や個人メモでは補いません。")
    return '\n'.join(lines)


def delivery_plan(day, owner_scope, space_scope, receipts):
    """合成台帳の設計検証用。実送信前には同じキーの原子的予約が別途必要。"""
    day_window(day)
    if not owner_scope or not space_scope:
        return {'status': 'unconfigured', 'key': None}
    key = hashlib.sha256(json.dumps(['persona-daily', 1, owner_scope, space_scope, day], ensure_ascii=False).encode()).hexdigest()
    state = receipts.get(key)
    if state is None:
        return {'status': 'ready', 'key': key}
    # pending/失敗/不明でも自動再送しない。内容変更でキーを変えない。
    return {'status': 'already_sent' if state == 'sent' else 'hold', 'key': key}
