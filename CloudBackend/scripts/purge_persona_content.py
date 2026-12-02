"""削除済みAIの投稿・本文キャッシュ・添付画像を物理削除する。本文の退避は作らない。"""
import argparse
import json
import uuid
from collections import Counter
from pathlib import Path

CONTENT = {'POSTS', 'ARTICLES', 'AI_LETTER', 'AI_LETTERS'}
PERSONA_CACHE = {'PERSONA_HISTORY', 'PERSONA_REST', 'GENERATION_PREFLIGHT'}


def partition(value):
    return value.split('#', 2)[2] if value.startswith('USER#') else value


def owner(row):
    for field in ('personaId', 'personaID', 'actorId', 'authorId'):
        if row.get(field):
            return str(row[field]).lower()
    return None


def plan(survey):
    targets, kept = set(survey['targetIds']), set(survey['keptIds'])
    if not targets or targets & kept or '00000000-0000-0000-0000-000000000001' in targets:
        raise ValueError('削除対象と保持人物の境界が不正です')
    for identity in targets | kept:
        uuid.UUID(identity)
    rows = survey['rows']
    content = [r for r in rows if owner(r) in targets and r.get('role') != 'human' and (
        partition(r['pk']) in CONTENT or (
            (partition(r['pk']) in ('WORKSPACE_POST', 'WORKSPACE_POSTS') or partition(r['pk']).startswith('WORKSPACE_THREAD#'))
            and r.get('role') == 'ai'))]
    ids = {r['id'] for r in content}
    kept_ids = {r['id'] for r in rows if r.get('id') and owner(r) in kept}
    if ids & kept_ids:
        raise ValueError('保持人物と投稿IDが競合しています')
    deletions = {(r['pk'], r['sk']): r for r in content}
    media_ids = set(ids)
    updates = []
    for row in rows:
        pk = partition(row['pk'])
        if (pk in PERSONA_CACHE and row['sk'].lower() in targets
                or pk in ('POST_MEDIA', 'POST_VIEWS') and row['sk'] in ids
                or pk in ('NEWS_USED', 'YOUTUBE_USED') and row.get('postId') in ids
                or pk == 'WORKSPACE_JOBS' and owner(row) in targets):
            deletions[(row['pk'], row['sk'])] = row
        if pk == 'WORKSPACE_THREADS' and owner(row) in targets:
            # 本人の発言は残し、削除済みAIとの紐付けと返信待ちだけを解除する。
            if row.get('lastId') in ids:
                raise ValueError('最終発言が削除対象の会話は、保持する発言の照合が必要です')
            updates.append(row)
        if pk == 'JOBS' and owner(row) in targets:
            media_ids.add(str(uuid.uuid5(uuid.NAMESPACE_URL, row['sk'])))
            media_ids.add(str(uuid.uuid5(uuid.NAMESPACE_URL, 'article-' + row['sk'])))
    if media_ids & kept_ids:
        raise ValueError('保持投稿の画像IDと競合しています')
    media = [r for r in rows if partition(r['pk']) == 'POST_MEDIA' and r['sk'] in ids]
    # 画像の所有先はUUIDのprefixで照合し、保持対象が同じobjectを参照していたら停止する。
    keys = {i['key'] for r in media for i in r.get('images', []) if i.get('key')}
    for r in rows:
        if partition(r['pk']) == 'POST_MEDIA' and r['sk'] not in ids:
            if (keys & {i.get('key') for i in r.get('images', [])}
                    or any(media_key_matches(i.get('key', ''), media_ids) for i in r.get('images', []))):
                raise ValueError('保持投稿と画像が共有されています')
    for key in keys:
        if not media_key_matches(key, media_ids):
            raise ValueError('対象投稿の画像prefixと一致しません')
    return {'deletions': list(deletions.values()), 'detachThreads': updates,
            'contentIds': sorted(ids), 'mediaIds': sorted(media_ids),
            'counts': dict(Counter(partition(r['pk']).split('#')[0] for r in deletions.values()))}


def media_key_matches(key, ids):
    parts = key.split('/')
    return len(parts) == 3 and parts[0] == 'media' and parts[1] in ids and parts[2].endswith('.jpg') and parts[2][:-4].isdigit()


def session(profile, account):
    import boto3
    import subprocess
    credentials = json.loads(subprocess.check_output(['aws', '--profile', profile,
        'configure', 'export-credentials', '--format', 'process'], text=True))
    result = boto3.Session(aws_access_key_id=credentials['AccessKeyId'],
        aws_secret_access_key=credentials['SecretAccessKey'], aws_session_token=credentials['SessionToken'],
        region_name='ap-northeast-1')
    if result.client('sts').get_caller_identity()['Account'] != account:
        raise ValueError('AWS接続先が一致しません')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--survey', required=True, type=Path)
    p.add_argument('--profile', required=True)
    p.add_argument('--account', required=True)
    p.add_argument('--apply', action='store_true')
    p.add_argument('--mark-only', action='store_true', help='本文なしの再取込防止IDだけを保存する')
    args = p.parse_args()
    survey = json.loads(args.survey.read_text())
    result = plan(survey)
    print('削除レコード', len(result['deletions']), result['counts'], '会話のAI紐付け解除', len(result['detachThreads']))
    if not args.apply:
        return
    from boto3.dynamodb.types import TypeSerializer
    encode = TypeSerializer().serialize
    s = session(args.profile, args.account)
    table = s.resource('dynamodb').Table(survey['table'])
    targets = survey['targetIds']
    if len(targets) > 45:
        raise ValueError('一度に処理できる人物数は45人までです')
    for identity in targets:
        if table.get_item(Key={'pk': 'PERSONAS', 'sk': identity}, ConsistentRead=True).get('Item'):
            raise ValueError('削除対象の人物が現在も登録されています')
    # 42人の不在を各transactionで再照合し、復元された人物のデータを消さない。
    guards = [{'ConditionCheck': {'TableName': survey['table'],
        'Key': {'pk': encode('PERSONAS'), 'sk': encode(identity)}, 'ConditionExpression': 'attribute_not_exists(pk)'}} for identity in targets]
    markers = []
    for identity in targets:
        if not table.get_item(Key={'pk': 'ERASED_PERSONAS', 'sk': identity}, ConsistentRead=True).get('Item'):
            markers.append({'Put': {'TableName': survey['table'],
                'Item': {'pk': encode('ERASED_PERSONAS'), 'sk': encode(identity)},
                'ConditionExpression': 'attribute_not_exists(pk)'}})
    if markers:
        s.client('dynamodb').transact_write_items(TransactItems=guards + markers)
    print('本文を含まない再取込防止ID', len(targets))
    if args.mark_only:
        return
    for offset in range(0, len(result['deletions']), 50):
        writes = []
        for row in result['deletions'][offset:offset + 50]:
            spec = {'TableName': survey['table'], 'Key': {'pk': encode(row['pk']), 'sk': encode(row['sk'])}}
            field = next((k for k in ('personaId', 'personaID', 'actorId', 'authorId') if row.get(k)), None)
            if field:
                spec.update(ConditionExpression='attribute_not_exists(pk) OR #owner = :owner',
                    ExpressionAttributeNames={'#owner': field}, ExpressionAttributeValues={':owner': encode(row[field])})
            writes.append({'Delete': spec})
        s.client('dynamodb').transact_write_items(TransactItems=guards + writes)
        print('DB削除完了', min(offset + 50, len(result['deletions'])))
    for row in result['detachThreads']:
        current = table.get_item(Key={'pk': row['pk'], 'sk': row['sk']}, ConsistentRead=True).get('Item')
        if current and owner(current) in targets:
            table.update_item(Key={'pk': row['pk'], 'sk': row['sk']},
                UpdateExpression='SET personaId = :none, pending = :no',
                ConditionExpression='personaId = :old AND lastId = :last',
                ExpressionAttributeValues={':none': None, ':no': False, ':old': row['personaId'], ':last': row['lastId']})
    # media以外の資料・プロフィール画像・バックアップbucketには触れない。
    resources = s.client('cloudformation').describe_stack_resources(StackName='secondbrain-personal')['StackResources']
    bucket = next(r['PhysicalResourceId'] for r in resources if r['LogicalResourceId'] == 'Documents')
    s3 = s.client('s3')
    versions = []
    for page in s3.get_paginator('list_object_versions').paginate(Bucket=bucket, Prefix='media/'):
        for row in page.get('Versions', []) + page.get('DeleteMarkers', []):
            if media_key_matches(row['Key'], set(result['mediaIds'])):
                versions.append({'Key': row['Key'], 'VersionId': row['VersionId']})
    for offset in range(0, len(versions), 1000):
        response = s3.delete_objects(Bucket=bucket, Delete={'Objects': versions[offset:offset + 1000], 'Quiet': True})
        if response.get('Errors'):
            raise RuntimeError('画像versionの削除に失敗しました')
    print('S3削除version数', len(versions), '画像object数', len({v['Key'] for v in versions}))
    record = {'deletedRecords': len(result['deletions']), 'counts': result['counts'],
              'detachedThreads': len(result['detachThreads']), 'deletedImageVersions': len(versions),
              'deletedImageObjects': len({v['Key'] for v in versions}), 'postIds': result['contentIds']}
    output = args.survey.with_name('erasure-result.json')
    output.write_text(json.dumps(record, ensure_ascii=False, indent=2)); output.chmod(0o600)


if __name__ == '__main__':
    main()
