"""YouTube新着3担当をアイコン・ヘッダー・取得設定付きで追加。既定はプレビュー。"""
import argparse
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from register_coffee_ai_personas import entries as build_entries, register
from domain import source_settings
import persona_assets
from youtube_discovery import DEFAULT_EXCLUDES

SUISEI = 'UC5CwaMl1eIgY8h02uZw7u8A'
PEKORA = 'UC1DCedRgGHBdm81E1llLhOQ'
MARINE = 'UCp6993wxpyDPHUpavwDFqgg'
POKEMON = 'UC_SI1j1d8vJo_rYMV5o_dRg'
MAFUMAFU = 'UCOTR1tcOAhjgi6YukrPpZxg'
ADO = 'UCln9P4Qm3-EAY4aiEPmRwEA'
SORARU = 'UCrALFGPubY9rNwVOOJUYu4g'

# handle、表示名、役割、紹介、検索テーマ、チャンネル、含む語、画像名、ヘッダー
SPECS = [
    ('youtube_vtuber', 'YouTube・VTuber新着', 'VTuber新着', '話題の新着動画をひとつ。', 'VTuber YouTube 新着動画',
     [SUISEI, PEKORA, MARINE], [], 'vtuber', 'city'),
    ('youtube_pokemon', 'YouTube・ポケモン新着', 'ポケモン新着', 'ポケモンの新着動画便。', 'ポケモン YouTube 新着動画',
     [POKEMON], [], 'pokemon', 'mint'),
    ('youtube_covers', 'YouTube・歌ってみた新着', '歌ってみた新着', '新しいカバー曲の入口。', '音楽 歌ってみた cover YouTube 新着動画',
     [MAFUMAFU, ADO, SORARU, SUISEI], ['歌ってみた', 'cover', 'カバー'], 'covers', 'lavender'),
]


def entries(now=None):
    common = ('YouTubeの新着動画を探す独立したAIアカウント。YouTubeや出演者・権利元の公式アカウントではない。'
        '文章の創作・評論より動画の発見を担当する。確認済みチャンネルの公開フィードから公開24時間以内・最低1000再生の動画だけを選ぶ。'
        '公開日時と確認時点の再生数を照合し、タイトルと動画URLをそのまま紹介する。未視聴の感想や動画内容・歌声・歌詞を補わない。'
        '噂・リーク・炎上・暴露・無断転載・なりすまし・釣り動画は紹介しない。条件に合わなければ投稿しない。'
        '人気は対象チャンネル内の累計再生数と公開後経過時間による選別であり、YouTube全体の急上昇順位や実測の再生増加率と呼ばない。'
        '会話でも設定した担当の候補だけを確認し、網羅性や常時監視を断言しない。')
    specs = [(handle, name, role, intro, topics, [], ['youtube.com'], common)
             for handle, name, role, intro, topics, channels, terms, image, header in SPECS]
    result = build_entries(now, specs)
    for item, spec in zip(result, SPECS):
        channels, terms, image, header = spec[5:]
        item.update(source_settings({'externalSearchMode': 'youtube', 'youtubeSettings': {
            'channelIds': channels, 'maxAgeHours': 24, 'minViews': 1000,
            'includeTerms': terms, 'excludeTerms': DEFAULT_EXCLUDES}}, item))
        item['headerTemplateId'] = header
        archive = json.loads(item['archive'])
        # Web会話は専用取得を使用。従来の番組表向けweb_search強制とは分離。
        archive['configuration']['liveInformationSearch'] = False
        item['archive'] = json.dumps(archive, ensure_ascii=False, separators=(',', ':'))
    return result


def main(entry_factory=entries, icon_names=None, description=None):
    import boto3
    parser = argparse.ArgumentParser(description=description or __doc__)
    for name in ('profile', 'account', 'table', 'bucket'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--icons', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    items = entry_factory()
    icon_names = [spec[7] for spec in SPECS] if icon_names is None else icon_names
    if len(items) != len(icon_names):
        raise ValueError('人物数とアイコン数が一致しません')
    credentials = json.loads(subprocess.check_output(['aws', '--profile', args.profile, 'configure', 'export-credentials', '--format', 'process'], text=True))
    session = boto3.Session(aws_access_key_id=credentials['AccessKeyId'], aws_secret_access_key=credentials['SecretAccessKey'],
        aws_session_token=credentials['SessionToken'], region_name='ap-northeast-1')
    if session.client('sts').get_caller_identity()['Account'] != args.account:
        raise ValueError('AWS接続先が不一致です')
    table = session.resource('dynamodb').Table(args.table)
    pending = []
    for item, image_name in zip(items, icon_names):
        old = table.get_item(Key={'pk': 'PERSONAS', 'sk': item['id']}, ConsistentRead=True).get('Item')
        print(item['name'], '登録済み・保持' if old else '追加予定')
        if old:
            if old['name'] != item['name']:
                raise ValueError('人物IDが別の設定に使用されています')
            continue
        raw = (args.icons / (image_name + '.jpg')).read_bytes()
        if not raw.startswith(b'\xff\xd8\xff') or len(raw) > persona_assets.MAX_ICON_BYTES:
            raise ValueError('256KB以下のJPEGを指定してください')
        pending.append((item, raw))
    if not args.apply:
        return
    s3 = session.client('s3')
    for item, raw in pending:
        info = persona_assets.metadata(raw)
        target = persona_assets.key(item['id'], info['sha256'])
        s3.put_object(Bucket=args.bucket, Key=target, Body=raw, ContentType='image/jpeg', ServerSideEncryption='AES256',
            Metadata={'sha256': info['sha256']}, ChecksumSHA256=base64.b64encode(hashlib.sha256(raw).digest()).decode())
        if s3.get_object(Bucket=args.bucket, Key=target)['Body'].read() != raw:
            raise ValueError('保存アイコンの照合に失敗しました')
        item['icon'] = info
    print('追加人数:', register(table, session.client('dynamodb'), [item for item, raw in pending], args.table))


if __name__ == '__main__':
    main()
