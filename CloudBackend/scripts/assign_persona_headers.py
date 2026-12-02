"""既存AIの固定ヘッダー割当をプレビューする。保存はWebの専用ボタンから行う。"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from persona_headers import TEMPLATE_IDS, choose


def main():
    import boto3
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('profile', 'account', 'table'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--ids', type=Path, required=True, help='既知の人物UUID一覧JSON。Query権限は追加しない')
    args = parser.parse_args()
    credentials = json.loads(subprocess.check_output(['aws', '--profile', args.profile, 'configure', 'export-credentials', '--format', 'process'], text=True))
    session = boto3.Session(aws_access_key_id=credentials['AccessKeyId'], aws_secret_access_key=credentials['SecretAccessKey'], aws_session_token=credentials.get('SessionToken'), region_name='ap-northeast-1')
    if session.client('sts').get_caller_identity()['Account'] != args.account:
        raise ValueError('AWS接続先が不一致です')
    table = session.resource('dynamodb').Table(args.table)
    identities = sorted(set(str(uuid.UUID(value)) for value in json.loads(args.ids.read_text())))
    items = []
    for identity in identities:
        item = table.get_item(Key={'pk': 'PERSONAS', 'sk': identity}, ConsistentRead=True).get('Item')
        if item:
            items.append(item)
    count = table.get_item(Key={'pk': 'SYSTEM', 'sk': 'PERSONA_COUNT'}, ConsistentRead=True).get('Item')
    if not count or int(count['personaCount']) != len(items):
        raise ValueError('既知IDで取得できた人物数 ' + str(len(items)) + ' と現在の総数 ' + str(count.get('personaCount') if count else '不明') + ' が一致しないため停止します')
    pending = [(p, choose(p)) for p in sorted(items, key=lambda p: p['sk']) if not p.get('headerTemplateId')]
    if len(pending) > 99:
        raise ValueError('原子的に適用できる上限を超えています')
    print(json.dumps({'total': len(items), 'assign': len(pending), 'preserve': len(items) - len(pending),
                      'templates': sorted(set(t for _, t in pending)),
                      'preview': [{'name': p.get('name'), 'headerTemplateId': t} for p, t in pending]}, ensure_ascii=False))


if __name__ == '__main__':
    main()
