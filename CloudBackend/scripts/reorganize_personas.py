"""退避済みの人物設定に対し、指定人物だけを条件付きtransactionで削除する。投稿は保持。"""
import argparse
import json
from pathlib import Path


def deletion_actions(snapshot, names):
    """DynamoDB wire形式の退避から、改訂照合付きの原子的な削除計画を作る。"""
    from boto3.dynamodb.types import TypeDeserializer, TypeSerializer
    decode, encode = TypeDeserializer().deserialize, TypeSerializer().serialize
    items = [{k: decode(v) for k, v in row.items()} for row in snapshot['items']]
    people = [row for row in items if row['pk'] == 'PERSONAS']
    counter = next(row for row in items if row['pk'] == 'SYSTEM' and row['sk'] == 'PERSONA_COUNT')
    if len(people) != int(counter['personaCount']):
        raise ValueError('全人物の退避が揃っていません')
    targets = [row for row in people if row['name'] in names]
    if {row['name'] for row in targets} != set(names) or len(targets) != len(names):
        raise ValueError('対象人物の欠落または名前の重複があります')
    if not targets or len(targets) > 48:
        raise ValueError('一度に指定できる削除は1〜48人です')
    table = snapshot['table']
    actions = []
    for row in targets:
        actions.append({'Delete': {'TableName': table,
            'Key': {'pk': encode('PERSONAS'), 'sk': encode(row['id'])},
            'ConditionExpression': 'revision = :r',
            'ExpressionAttributeValues': {':r': encode(row['revision'])}}})
        actions.append({'Delete': {'TableName': table,
            'Key': {'pk': encode('PERSONA_FOLLOWS'), 'sk': encode(row['id'])}}})
    actions.append({'Update': {'TableName': table,
        'Key': {'pk': encode('SYSTEM'), 'sk': encode('PERSONA_COUNT')},
        'UpdateExpression': 'SET personaCount = :next', 'ConditionExpression': 'personaCount = :old',
        'ExpressionAttributeValues': {':next': encode(len(people) - len(targets)), ':old': encode(len(people))}}})
    return actions, targets


def main():
    import boto3
    import subprocess
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snapshot', required=True, type=Path)
    p.add_argument('--names', required=True, type=Path, help='削除する表示名のJSON配列')
    p.add_argument('--updates', type=Path, help='同時に更新する残存人物のJSON配列')
    p.add_argument('--profile', required=True)
    p.add_argument('--account', required=True)
    p.add_argument('--apply', action='store_true')
    args = p.parse_args()
    snapshot = json.loads(args.snapshot.read_text())
    actions, targets = deletion_actions(snapshot, json.loads(args.names.read_text()))
    if args.updates:
        from boto3.dynamodb.types import TypeSerializer, TypeDeserializer
        encode, decode = TypeSerializer().serialize, TypeDeserializer().deserialize
        originals = {row['id']['S']: {k: decode(v) for k,v in row.items()} for row in snapshot['items'] if row['pk']['S']=='PERSONAS'}
        updates = json.loads(args.updates.read_text())
        surviving = set(originals) - {row['id'] for row in targets}
        if {row['id'] for row in updates} != surviving or len(updates) != len(surviving):
            raise ValueError('更新対象は残す人物全員と一致させてください')
        for row in updates:
            old = originals[row['id']]
            if row.get('pk') != 'PERSONAS' or row.get('sk') != row['id'] or row['revision'] != old['revision'] + 1:
                raise ValueError('更新先または改訂番号が不正です')
            actions.append({'Put': {'TableName': snapshot['table'], 'Item': {k:encode(v) for k,v in row.items()},
                'ConditionExpression': 'revision = :r', 'ExpressionAttributeValues': {':r':encode(old['revision'])}}})
        if len(actions)>100:
            raise ValueError('transaction上限を超えます')
    print('削除対象:', len(targets), '人')
    for row in targets:
        print(row['id'], row['name'])
    if not args.apply:
        return
    credentials = json.loads(subprocess.check_output(['aws', '--profile', args.profile,
        'configure', 'export-credentials', '--format', 'process'], text=True))
    session = boto3.Session(aws_access_key_id=credentials['AccessKeyId'],
        aws_secret_access_key=credentials['SecretAccessKey'], aws_session_token=credentials['SessionToken'],
        region_name='ap-northeast-1')
    if session.client('sts').get_caller_identity()['Account'] != args.account:
        raise ValueError('AWS接続先が不一致です')
    client = session.client('dynamodb')
    client.transact_write_items(TransactItems=actions)
    for row in targets:
        for partition in ('PERSONAS', 'PERSONA_FOLLOWS'):
            found = client.get_item(TableName=snapshot['table'],
                Key={'pk': {'S': partition}, 'sk': {'S': row['id']}}, ConsistentRead=True).get('Item')
            if found:
                raise RuntimeError('削除結果の再取得が一致しません')
    if args.updates:
        for row in updates:
            found = client.get_item(TableName=snapshot['table'], Key={'pk':{'S':'PERSONAS'},'sk':{'S':row['id']}}, ConsistentRead=True)['Item']
            if found != {k:encode(v) for k,v in row.items()}:
                raise RuntimeError('更新設定の再取得が一致しません')
    print('設定・フォローの削除と更新を再取得で確認。既存投稿・画像は保持。')


if __name__ == '__main__':
    main()
