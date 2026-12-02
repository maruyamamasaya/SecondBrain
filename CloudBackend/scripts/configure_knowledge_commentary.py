"""配布・人物登録後に専属解説を有効化し、直近の元投稿を各1件だけ初回候補へ追加。"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import knowledge_commentary as c


def configure(table, apply=False):
    for source, actor in c.PAIRS.items():
        for identity in (source, actor):
            p = table.get_item(Key={'pk':'PERSONAS','sk':identity},ConsistentRead=True).get('Item')
            follow = table.get_item(Key={'pk':'PERSONA_FOLLOWS','sk':identity},ConsistentRead=True).get('Item',{})
            if not p or not p.get('enabled') or not follow.get('following'):
                raise ValueError('対象AIの登録・有効・フォローを確認してください')
    old = table.get_item(Key={'pk':'SYSTEM','sk':c.SETTING_KEY},ConsistentRead=True).get('Item')
    if old and not old.get('enabled'):
        raise ValueError('既存の停止設定を自動で解除しません')
    latest, cursor = {}, None
    for _ in range(5):
        args = dict(KeyConditionExpression='pk = :pk',ExpressionAttributeValues={':pk':'POSTS'},
                    ScanIndexForward=False,ConsistentRead=True,Limit=100)
        if cursor: args['ExclusiveStartKey'] = cursor
        page = table.query(**args)
        for p in page.get('Items',[]):
            if p.get('personaId') in c.PAIRS and not p.get('parentId') and p.get('sources'):
                latest.setdefault(p['personaId'],p)
        cursor = page.get('LastEvaluatedKey')
        if len(latest) == 4 or not cursor: break
    print('専属4人・元担当4人の登録とフォローを確認。初回候補:',len(latest),'件')
    if not apply:
        print('プレビューのみ。有効化・候補保存なし'); return
    setting = old or {'pk':'SYSTEM','sk':c.SETTING_KEY,'enabled':True,'revision':1,
                      'createdAt':datetime.now(timezone.utc).isoformat()}
    if not old:
        table.put_item(Item=setting,ConditionExpression='attribute_not_exists(pk)')
    class Store:
        def get(self,pk,sk):
            return table.get_item(Key={'pk':pk,'sk':sk},ConsistentRead=True).get('Item')
    added = 0
    for parent in latest.values():
        actions = c.enqueue_actions(Store(),parent)
        for action in actions:
            item = action['Put']['Item']
            if not table.get_item(Key={'pk':item['pk'],'sk':item['sk']},ConsistentRead=True).get('Item'):
                table.put_item(**action['Put']);added += 1
    print('有効化済み。追加した初回候補:',added,'件。元投稿の10〜25分後が実行対象。')


if __name__ == '__main__':
    import boto3
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('profile','account','table'): p.add_argument('--'+name,required=True)
    p.add_argument('--apply',action='store_true');a=p.parse_args()
    credentials=json.loads(subprocess.check_output(['aws','--profile',a.profile,'configure','export-credentials','--format','process'],text=True))
    session=boto3.Session(aws_access_key_id=credentials['AccessKeyId'],aws_secret_access_key=credentials['SecretAccessKey'],aws_session_token=credentials.get('SessionToken'),region_name='ap-northeast-1')
    if session.client('sts').get_caller_identity()['Account'] != a.account: raise ValueError('AWS接続先が不一致です')
    configure(session.resource('dynamodb').Table(a.table),a.apply)
