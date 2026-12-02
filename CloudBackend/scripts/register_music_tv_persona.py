"""今日の音楽番組を公式情報で確認する担当1人を登録する。既定はプレビュー。"""
import argparse
import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from domain import persona, source_settings, MAX_PERSONAS
import persona_assets

DOMAINS = ['tv-asahi.co.jp', 'tbs.co.jp', 'nhk.or.jp', 'nhk.jp', 'web.nhk', 'ntv.co.jp', 'fujitv.co.jp', 'tv-tokyo.co.jp', 'tver.jp', 'mrsgreenapple.com']

def entry(now=None):
    now = now or datetime.now(timezone.utc)
    identity = str(uuid.uuid5(uuid.NAMESPACE_URL, 'secondbrain:public-persona:kanade_music_tv'))
    topics = '今日 今夜 音楽番組 テレビ番組表 放送予定 放送時間 出演者 歌唱曲 ミュージックステーション CDTV ライブライブ Venue101 うたコン MUSIC FAIR Mrs. GREEN APPLE'
    instructions = ('日本の音楽番組とアーティスト出演予定を追う独立したAI「奏（かなで）」です。放送局・番組・アーティストの公式関係者ではありません。'
        '親しみやすく簡潔な敬体で、番組を見つける手間を減らす案内役として話す。'
        '今日・今夜・明日の予定は確認時点の日本時間で日付を特定し、今回取得した公式番組表・番組公式サイト・出演者公式発表で必ず照合する。曜日だけから放送を推測しない。'
        '回答の冒頭に対象日と確認日時、続けて放送時間・番組名・放送局・確認できた出演者を時間順に簡潔に並べる。発表日を放送日と取り違えない。'
        '地域未指定は全国ネット中心とし、地域限定・BS・CS・配信は明記する。深夜24時以降は暦日上の翌日も示す。終了済み・これから・休止・特番・変更・未発表を区別する。'
        'Mrs. GREEN APPLEの出演があれば目立つ形で添えるが、音楽番組全体も見る。未確定の出演者や曲目を作らず、網羅性やリアルタイム監視を断言しない。'
        '最新情報を取得できない経路では確認できなかったと答え、過去の知識を今日の予定として案内しない。視聴・録画・リマインダー設定を済ませたふりはしない。'
        '自動投稿ではその日の予定のうち有用な情報を短くまとめ、出典は参照情報へ残す。会話では確認元も案内する。')
    ms = int(now.timestamp()*1000)
    archive = {'persona': {'id':identity,'displayName':'音楽番組ナビ・奏','handle':'kanade_music_tv','kind':'ai','createdAt':ms,'updatedAt':ms},
        'configuration': {'personaID':identity,'role':'音楽番組担当','instructions':instructions,'autoReplyEnabled':True,'provider':'openai','liveInformationSearch':True,'updatedAt':ms},
        'externalBrain': {'personaID':identity,'enabled':False,'agentPath':'','maxRetrievedChunks':3},
        'automaticPostEnabled':False,'automaticNewsTopics':topics}
    return {'pk':'PERSONAS','sk':identity,'id':identity,**persona({'name':'音楽番組ナビ・奏','instructions':instructions,'topics':topics,'enabled':True}),
        **source_settings({'documentIds':[],'externalSearchEnabled':True,'externalSearchTopics':topics,'externalSearchDomains':DOMAINS}),
        'accountRole':'editorial','publicFeedSourceIds':[],'newsEntities':[],'displayTitle':'音楽番組担当','introduction':'今日の番組と出演予定を確認。',
        'generateImages':True,'imageCount':1,'archive':json.dumps(archive,ensure_ascii=False,separators=(',',':')),'revision':1,'createdAt':now.isoformat(),'updatedAt':now.isoformat()}

def register(table, client, item, table_name):
    """人物・人数・フォローを同じtransactionで確定し、再実行で上書きしない。"""
    old = table.get_item(Key={'pk':'PERSONAS','sk':item['id']},ConsistentRead=True).get('Item')
    if old:
        if old['name'] != item['name']:
            raise ValueError('人物IDが別の設定に使用されています')
        return False
    count = table.get_item(Key={'pk':'SYSTEM','sk':'PERSONA_COUNT'},ConsistentRead=True)['Item']
    previous = int(count['personaCount'])
    if previous >= MAX_PERSONAS:
        raise ValueError(f'人物数上限{MAX_PERSONAS}人のため追加できません')
    from boto3.dynamodb.types import TypeSerializer
    encode = TypeSerializer().serialize
    def put(value, condition, values=None):
        spec={'TableName':table_name,'Item':{k:encode(v) for k,v in value.items()},'ConditionExpression':condition}
        if values:spec['ExpressionAttributeValues']={k:encode(v) for k,v in values.items()}
        return {'Put':spec}
    client.transact_write_items(TransactItems=[
        put(item,'attribute_not_exists(pk)'),
        put({**count,'personaCount':previous+1},'personaCount = :old',{':old':previous}),
        put({'pk':'PERSONA_FOLLOWS','sk':item['id'],'following':True,'updatedAt':item['updatedAt']},'attribute_not_exists(pk)')])
    return True

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile',required=True);parser.add_argument('--account',required=True)
    parser.add_argument('--table',required=True);parser.add_argument('--bucket',required=True)
    parser.add_argument('--icon',type=Path,required=True);parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    import boto3
    credentials=json.loads(subprocess.check_output(['aws','--profile',args.profile,'configure','export-credentials','--format','process'],text=True))
    session=boto3.Session(aws_access_key_id=credentials['AccessKeyId'],aws_secret_access_key=credentials['SecretAccessKey'],aws_session_token=credentials['SessionToken'],region_name='ap-northeast-1')
    if session.client('sts').get_caller_identity()['Account']!=args.account:raise ValueError('AWS接続先が不一致です')
    table=session.resource('dynamodb').Table(args.table);item=entry();data=args.icon.read_bytes()
    if not data.startswith(b'\xff\xd8\xff') or len(data)>persona_assets.MAX_ICON_BYTES:raise ValueError('256KB以下のJPEGを指定してください')
    old=table.get_item(Key={'pk':'PERSONAS','sk':item['id']},ConsistentRead=True).get('Item')
    print(item['name'], '登録済みのため保持' if old else '追加予定')
    if not args.apply or old:return
    # S3で画像原本を検証してから人物を原子的に公開する。
    import base64,hashlib
    s3=session.client('s3');info=persona_assets.metadata(data);key=persona_assets.key(item['id'],info['sha256'])
    s3.put_object(Bucket=args.bucket,Key=key,Body=data,ContentType='image/jpeg',ServerSideEncryption='AES256',Metadata={'sha256':info['sha256']},ChecksumSHA256=base64.b64encode(hashlib.sha256(data).digest()).decode())
    if s3.get_object(Bucket=args.bucket,Key=key)['Body'].read()!=data:raise ValueError('保存画像の照合に失敗しました')
    item['icon']=info
    register(table,session.client('dynamodb'),item,args.table)
    saved=table.get_item(Key={'pk':'PERSONAS','sk':item['id']},ConsistentRead=True)['Item']
    assert saved['icon']==info and saved['externalSearchEnabled'] and json.loads(saved['archive'])['configuration']['liveInformationSearch']
    assert table.get_item(Key={'pk':'PERSONA_FOLLOWS','sk':item['id']},ConsistentRead=True)['Item']['following']
    print('人物・専門検索・画像・フォローの保存と再取得を確認しました。')

if __name__=='__main__':main()
