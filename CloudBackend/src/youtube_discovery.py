"""本人・公式チャンネルの公開RSSで新着動画を選ぶ。AI推測の日時や再生数は使わない。"""
import hashlib
import re
import unicodedata
from datetime import datetime, timedelta
from decimal import Decimal
from urllib.request import Request, build_opener
from urllib.error import URLError
from xml.etree import ElementTree as ET
from news import NoRedirect
from domain import Invalid

NS = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015',
      'm': 'http://search.yahoo.com/mrss/'}
DEFAULT_EXCLUDES = ['切り抜き', '転載', 'リーク', '流出', '暴露', '炎上', '誹謗', '閲覧注意', '釣り', '重大発表の真相']


def settings(value):
    if not isinstance(value, dict) or set(value) - {'channelIds', 'maxAgeHours', 'minViews', 'includeTerms', 'excludeTerms', 'discoveryMode'}:
        raise Invalid('YouTubeの選別設定を確認してください')
    channels = value.get('channelIds', [])
    if (not isinstance(channels, list) or len(channels) > 200
            or any(not isinstance(c, str) or not re.fullmatch(r'UC[\w-]{22}', c, re.ASCII) for c in channels)):
        raise Invalid('YouTubeチャンネルIDはUCで始まる24文字、最大200件です')
    age, views = value.get('maxAgeHours', 24), value.get('minViews', 1000)
    # DynamoDBの読込は整数もDecimalになる。HTTPのfloatやboolは受理しない。
    age = int(age) if isinstance(age, Decimal) and age.is_finite() and age == age.to_integral_value() else age
    views = int(views) if isinstance(views, Decimal) and views.is_finite() and views == views.to_integral_value() else views
    if type(age) is not int or not 1 <= age <= 24 or type(views) is not int or not 0 <= views <= 1_000_000_000:
        raise Invalid('YouTubeは公開後1〜24時間、最低再生数0〜10億で指定してください')
    result = {'channelIds': sorted(set(channels)), 'maxAgeHours': age, 'minViews': views}
    for field, default in [('includeTerms', []), ('excludeTerms', DEFAULT_EXCLUDES)]:
        terms = value.get(field, default)
        if (not isinstance(terms, list) or len(terms) > 30 or any(not isinstance(t, str) or not t.strip()
                or len(t) > 60 or any(unicodedata.category(c).startswith('C') for c in t) for t in terms)):
            raise Invalid('YouTubeのタイトル条件は各60文字以内・30件までです')
        result[field] = sorted(set(t.strip() for t in terms))
    mode = value.get('discoveryMode')
    if mode is not None:
        if mode not in ('channels', 'hololive', 'covers'):
            raise Invalid('YouTubeの探索方式を確認してください')
        result['discoveryMode'] = mode
    return result


def read_feed(channel):
    # 設定に任意URLを受け取らず、固定HTTPS hostへだけ接続。redirectもしない。
    url = 'https://www.youtube.com/feeds/videos.xml?channel_id=' + channel
    with build_opener(NoRedirect()).open(Request(url, headers={
            'User-Agent': 'SecondBrain-YouTubeDiscovery/1.0', 'Accept-Encoding': 'identity'}), timeout=3) as response:
        raw = response.read(600_001)
    if len(raw) > 600_000 or b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        raise ValueError('invalid_youtube_feed')
    return raw


def normalize(value):
    return unicodedata.normalize('NFKC', value).casefold()


def parse(raw, channel, config, now):
    if len(raw) > 600_000 or b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        raise ValueError('invalid_youtube_feed')
    root = ET.fromstring(raw)
    # 一部feedのroot channelIdはUCを省略するため、author URIと各entryの両方で照合。
    if root.findtext('a:author/a:uri', namespaces=NS) != 'https://www.youtube.com/channel/' + channel:
        raise ValueError('youtube_channel_mismatch')
    result = []
    for entry in root.findall('a:entry', NS)[:15]:
        try:
            video_id = entry.findtext('yt:videoId', '', NS)
            if not re.fullmatch(r'[\w-]{11}', video_id, re.ASCII) or entry.findtext('yt:channelId', '', NS) != channel:
                continue
            title = entry.findtext('a:title', '', NS).strip()
            author = entry.findtext('a:author/a:name', '', NS).strip()
            published = datetime.fromisoformat(entry.findtext('a:published', '', NS).replace('Z', '+00:00'))
            stats = entry.find('m:group/m:community/m:statistics', NS)
            count = stats.get('views', '') if stats is not None else ''
            if not re.fullmatch(r'[0-9]{1,15}', count):
                continue
            views = int(count)
            if not published.tzinfo or not now - timedelta(hours=config['maxAgeHours']) <= published <= now:
                continue
            if not title or len(title) > 300 or not author or len(author) > 200 or any(unicodedata.category(c).startswith('C') for c in title + author):
                continue
            clean = normalize(title)
            if views < config['minViews'] or any(normalize(t) in clean for t in config['excludeTerms']):
                continue
            if config['includeTerms'] and not any(normalize(t) in clean for t in config['includeTerms']):
                continue
            url = 'https://www.youtube.com/watch?v=' + video_id
            # 累計/経過時間は候補の順位用。実測した伸び率・全YouTube急上昇とは呼ばない。
            score = views / max(1, (now - published).total_seconds() / 3600)
            result.append({'id': 'youtube-' + video_id, 'videoId': video_id, 'channelId': channel,
                'title': title, 'channelTitle': author, 'publishedAt': published.isoformat(),
                'checkedAt': now.isoformat(), 'viewCount': views, 'url': url, '_score': score,
                'sha256': hashlib.sha256(video_id.encode()).hexdigest(),
                'excerpt': f'YouTube公開動画 / {author}\n公開: {published.isoformat()}\n確認: {now.isoformat()}\n再生数: {views}\n{title}'})
        except (ValueError, TypeError, OverflowError):
            continue
    return result


def discover(actor, now, reader=None, used=None, request=None, model=None, table=None):
    config = settings(actor.get('youtubeSettings', {}))
    channels = list(config['channelIds'])
    mode = config.get('discoveryMode', 'channels')
    if mode == 'hololive':
        import json
        from pathlib import Path
        directory = json.loads(Path(__file__).with_name('youtube_hololive_channels.json').read_text())
        channels = sorted(set(channels) | {c for row in directory['talents'] for c in row['channelIds']})
    elif mode == 'covers' and request and model:
        channels = list(dict.fromkeys(cover_channels(now, request, model) + channels))
    # 毎回全チャンネルをHTTP取得せず5分単位で巡回。失敗しても次の枠へ進む。
    if len(channels) > 12:
        offset = ((int(now.timestamp()) // 300) * 12) % len(channels)
        channels = (channels + channels)[offset:offset + 12]
    videos = {}
    if mode == 'hololive' and table is not None:
        channels = sorted({c for row in directory['talents'] for c in row['channelIds']})
        for channel in channels:
            cached = table.get_item(Key={'pk': 'YOUTUBE_FEEDS', 'sk': channel}, ConsistentRead=True).get('Item', {})
            for video in cached.get('videos', []):
                published = datetime.fromisoformat(video['publishedAt'])
                if (now - timedelta(hours=config['maxAgeHours']) <= published <= now
                        and int(video['viewCount']) >= config['minViews']
                        and not any(normalize(t) in normalize(video['title']) for t in config['excludeTerms'])
                        and (not config['includeTerms'] or any(normalize(t) in normalize(video['title']) for t in config['includeTerms']))
                        and (not used or not used(video['videoId']))):
                    video = dict(video)
                    # DynamoDBのDecimalをJSONへ渡す前に公開APIと同じ整数へ戻す。
                    video['viewCount'] = int(video['viewCount'])
                    video['_score'] = int(video['viewCount']) / max(1, (now - published).total_seconds() / 3600)
                    videos[video['videoId']] = video
        channels = []
    for channel in channels:
        try:
            for video in parse((reader or read_feed)(channel), channel, config, now):
                if not used or not used(video['videoId']):
                    videos[video['videoId']] = video
        except (URLError, OSError, ValueError, ET.ParseError):
            continue
    ranked = sorted(videos.values(), key=lambda v: (-v['_score'], v['videoId']))
    for video in ranked:
        video.pop('_score', None)
    return ranked[:1]


def watch_channel(video_id):
    """検索が返したIDをYouTube実ページで照合。任意hostへは接続しない。"""
    if not re.fullmatch(r'[\w-]{11}', video_id, re.ASCII):
        return None
    with build_opener(NoRedirect()).open(Request('https://www.youtube.com/watch?v=' + video_id,
            headers={'User-Agent': 'SecondBrain-YouTubeDiscovery/1.0', 'Accept-Encoding': 'identity'}), timeout=3) as response:
        raw = response.read(3_000_001)
    if len(raw) > 3_000_000:
        return None
    page = raw.decode('utf-8', errors='replace')
    import json
    match = re.search(r'(?:var\s+)?ytInitialPlayerResponse\s*=\s*', page)
    if not match:
        return None
    try:
        player, _ = json.JSONDecoder().raw_decode(page[match.end():])
        details = player.get('videoDetails', {})
        channel = details.get('channelId', '')
        return channel if details.get('videoId') == video_id and re.fullmatch(r'UC[\w-]{22}', channel, re.ASCII) else None
    except (ValueError, TypeError):
        return None


def cover_channels(now, request, model):
    """知名度を固定せず公開検索で候補発見。日時・再生数・タイトルは後段RSSで実測する。"""
    from urllib.parse import urlsplit, parse_qs
    day = now.strftime('%Y-%m-%d')
    data = request({'model': model, 'store': False, 'max_output_tokens': 2048,
        'instructions': 'YouTubeの公開動画を検索する。大手だけでなく個人・新人・小規模チャンネルを含む歌ってみた・カバーの新着を探す。投稿者本人の動画を優先し、切り抜き・転載を除外。実在する視聴URLを出典付きで示す。見つからなければ空とする。再生数や公開日時を推測しない。',
        'input': '確認日: ' + day + '。直近24時間の歌ってみた cover カバー 新人 個人勢 新着動画。',
        'tools': [{'type': 'web_search', 'search_context_size': 'low', 'filters': {'allowed_domains': ['youtube.com']}}],
        'tool_choice': {'type': 'web_search'}, 'max_tool_calls': 1, 'reasoning': {'effort': 'low'}}, timeout=30)
    if not any(o.get('type') == 'web_search_call' and o.get('status') == 'completed' for o in data.get('output', [])):
        return []
    ids = []
    for item in data.get('output', []):
        for part in item.get('content', []) if item.get('type') == 'message' else []:
            for citation in part.get('annotations', []):
                if citation.get('type') != 'url_citation':
                    continue
                try:
                    url = urlsplit(citation.get('url', ''))
                    video = parse_qs(url.query).get('v', [''])[0] if url.path == '/watch' else ''
                    if url.scheme == 'https' and url.hostname in ('youtube.com', 'www.youtube.com') and re.fullmatch(r'[\w-]{11}', video, re.ASCII):
                        ids.append(video)
                except (ValueError, TypeError):
                    continue
    channels = []
    for video in list(dict.fromkeys(ids))[:8]:
        try:
            channel = watch_channel(video)
            if channel and channel not in channels:
                channels.append(channel)
        except (URLError, OSError, ValueError):
            continue
    return channels


def body(sources):
    return '\n'.join([sources[0]['title'], sources[0]['url']]) if sources else ''


def refresh_hololive(table, now, reader=None):
    """公式所属一覧を12チャンネルずつ共有取得。AI・有料検索は使わない。"""
    import json
    from pathlib import Path
    from concurrent.futures import ThreadPoolExecutor
    directory = json.loads(Path(__file__).with_name('youtube_hololive_channels.json').read_text())
    channels = sorted({c for row in directory['talents'] for c in row['channelIds']})
    slot = int(now.timestamp()) // 900
    offset = (slot * 12) % len(channels)
    selected = (channels + channels)[offset:offset + 12]
    config = settings({'maxAgeHours': 24, 'minViews': 0})
    def fetch(channel):
        try:
            old = table.get_item(Key={'pk': 'YOUTUBE_FEEDS', 'sk': channel}, ConsistentRead=True).get('Item', {})
            if int(old.get('refreshSlot', -1)) >= slot:
                return 'cached'
            videos = parse((reader or read_feed)(channel), channel, config, now)
            for v in videos:
                v.pop('_score', None)
            table.put_item(Item={'pk': 'YOUTUBE_FEEDS', 'sk': channel, 'videos': videos,
                'refreshSlot': slot, 'checkedAt': now.isoformat(), 'expiresAt': int(now.timestamp()) + 86400},
                ConditionExpression='attribute_not_exists(refreshSlot) OR refreshSlot < :slot',
                ExpressionAttributeValues={':slot': slot})
            return 'ok'
        except Exception:
            return 'failed'
    states = list(ThreadPoolExecutor(max_workers=4).map(fetch, selected))
    return {'channels': len(channels), 'checked': len(selected), 'ok': states.count('ok'), 'failed': states.count('failed')}
