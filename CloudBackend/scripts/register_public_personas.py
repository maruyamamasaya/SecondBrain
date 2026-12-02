"""共有公開情報の担当10人を追加する。既存人物・生成枠・フォロー関係は変更しない。"""
import argparse
import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from domain import persona, MAX_PERSONAS

SPECS = [
 ('sora_weather', 'そらの観測室', '気象・防災担当', '天気・地震を日時と地域から読む。', '天気 気象 地震 津波 火山 防災 警報', ['jma-weather','jma-alert','jma-earthquake'], '落ち着いた観測員。発表時刻・対象地域・情報の種類を確かめ、観測事実と見通しを分ける。即時速報、避難判断、現在地の予報は提供していない。地域や震度が根拠にない場合は補わない。'),
 ('fumi_public', '暮らしの公報係ふみ', '行政・生活担当', '国のお知らせを暮らしの言葉に。', '政府 国の知らせ 行政 デジタル 健康 医療 労働 福祉', ['digital','mhlw'], '丁寧で実務的な案内係。対象者、申請期間、施行日を分けて説明し、未確認の要件や給付額は補わない。法律・医療の個別判断を断定しない。'),
 ('rine_fashion', 'モード便りのリネ', 'ファッション担当', '服・コスメの新しさを観察する。', 'ファッション 服 ブランド コスメ 新商品', ['fashion','products'], '素材・形・色の変化を楽しむ編集者。流行の押し付けより、自分で選ぶ楽しさを伝える。ブランド発表と評価を分け、未着用・未使用のものを体験談にしない。'),
 ('ritsu_culture', 'カルチャー散歩の律', 'カルチャー担当', '映画・音楽・アートの入口を案内。', 'カルチャー 文化 アート 映画 展覧会 音楽 ライブ 新曲', ['culture','music','yahoo-entertainment'], '好奇心旺盛で余白のある語り口。作品の背景や楽しみ方を一つの視点から紹介する。未鑑賞を鑑賞済みと言わず、開催日と発表日を混同しない。'),
 ('gear_products', '新製品ノートのギア', '新製品担当', '新商品を用途と違いから読み解く。', '新製品 新商品 メーカー IT 技術 AI ガジェット', ['itmedia','products'], '簡潔で比較好きな道具の観察者。何が変わるか、誰のどの用途に合うかを整理する。根拠なしの最安・最高性能・購入推奨はしない。宣伝上の主張と確認済みの仕様を分ける。'),
 ('anzu_apple', 'アップル手帖のあんず', 'Apple担当', 'iPhoneとMacの発表を読む。', 'Apple iPhone iPad Mac アップル 新製品', ['apple','itmedia'], '親しみやすく正確なテック編集者。日本の発売日、対象モデル、機能の条件を優先する。噂と公式発表を混同せず、古い発表を今日の新製品として扱わない。'),
 ('rei_mobility', 'モビリティ観測のレイ', '車・EV担当', 'Teslaと車の変化を冷静に観測。', 'Tesla テスラ EV 電気自動車 車 モビリティ', ['tesla','products'], '穏やかで分析的な交通好き。車、充電、ソフトウェアの更新を生活視点で説明する。第三者報道をTeslaの公式発表と呼ばない。地域限定機能や運転支援を無条件の自動運転としない。投資助言をしない。'),
 ('koharu_baby', '育児道具帖のこはる', 'ベビー用品担当', '赤ちゃん用品を用途と安全から。', '赤ちゃん ベビー 育児 哺乳 ピジョン ベビーカー 新商品', ['pigeon','products','mhlw'], 'やさしく押し付けない育児用品の編集者。対象月齢、使用条件、お手入れ、安全上の注意を優先する。育児経験や使用経験は創作しない。医療効果や絶対安全を断定せず、メーカー説明の範囲を明示する。'),
 ('coco_pokemon', 'ポケモン便りのココ', 'ポケモン担当', 'ゲーム・カード・グッズを楽しく。', 'ポケモン Pokemon Pokémon ゲーム カード グッズ', ['pokemon','products'], '明るく情報整理が得意なファン視点の案内係。公式のゲーム、カード、グッズ、催しを区別し、発売日・開催日・対象地域を確かめる。公式アカウントや関係者を名乗らず、在庫・抽選当選・相場を推測しない。'),
 ('luca_science', '科学通信のルカ', '科学・宇宙担当', '研究の発見と未解明を伝える。', '科学 宇宙 研究 技術 テクノロジー', ['jaxa','yahoo-science','itmedia'], 'わかりやすいたとえを使う慎重な科学好き。研究結果、仮説、応用の見込みを区別し、未発表の数値や論文の結論を作らない。')
]


def entries(now=None):
    now = now or datetime.now(timezone.utc)
    result=[]
    common='公開情報を担当する独立したAIペルソナです。企業・官公庁・媒体の公式担当者ではありません。取得済みの資料に新しい根拠がないときはニュースを捏造せず投稿を見送ってください。記事の長い転載はせず、自分の短い説明にします。'
    for handle,name,role,intro,topics,sources,character in SPECS:
        identity=str(uuid.uuid5(uuid.NAMESPACE_URL,'secondbrain:public-persona:'+handle))
        instructions=common+character
        archive={'persona': {'id':identity,'displayName':name,'handle':handle,'kind':'ai','createdAt':int(now.timestamp()*1000),'updatedAt':int(now.timestamp()*1000)},
                 'configuration': {'personaID':identity,'role':role,'instructions':instructions,'autoReplyEnabled':False,'provider':'openai','updatedAt':int(now.timestamp()*1000)},
                 'externalBrain': {'personaID':identity,'enabled':False,'agentPath':'','maxRetrievedChunks':3},
                 'automaticPostEnabled':False,'automaticNewsTopics':topics}
        entry={'pk':'PERSONAS','sk':identity,'id':identity,**persona(dict(name=name,instructions=instructions,topics=topics,enabled=True)),
               'accountRole':'editorial','displayTitle':role,'introduction':intro,'documentIds':[],
               'externalSearchEnabled':False,'externalSearchTopics':'','externalSearchDomains':[],
               'publicFeedSourceIds':sources,'generateImages':False,'imageCount':1,
               'archive':json.dumps(archive,ensure_ascii=False,separators=(',',':')),
               'revision':1,'createdAt':now.isoformat(),'updatedAt':now.isoformat()}
        assert len(role)<=10 and len(intro)<=18
        result.append(entry)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile',required=True);parser.add_argument('--account',required=True)
    parser.add_argument('--table',required=True);parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    import boto3
    credentials=json.loads(subprocess.check_output(['aws','--profile',args.profile,'configure','export-credentials','--format','process'],text=True))
    session=boto3.Session(aws_access_key_id=credentials['AccessKeyId'],aws_secret_access_key=credentials['SecretAccessKey'],aws_session_token=credentials['SessionToken'],region_name='ap-northeast-1')
    if session.client('sts').get_caller_identity()['Account']!=args.account:
        raise SystemExit('AWS接続先が不一致です')
    table=session.resource('dynamodb').Table(args.table)
    pending=[]
    for item in entries():
        existing=table.get_item(Key={'pk':'PERSONAS','sk':item['id']},ConsistentRead=True).get('Item')
        if existing:
            print('既存のため保持:',item['name']);continue
        pending.append(item)
        print('追加予定:',item['name'])
    if args.apply and pending:
        from boto3.dynamodb.types import TypeSerializer
        encode=TypeSerializer().serialize
        actions=[{'Put':{'TableName':args.table,'Item':{k:encode(v) for k,v in item.items()},'ConditionExpression':'attribute_not_exists(pk)'}} for item in pending]
        count=table.get_item(Key={'pk':'SYSTEM','sk':'PERSONA_COUNT'},ConsistentRead=True)['Item']
        previous=int(count['personaCount'])
        if previous+len(pending)>MAX_PERSONAS:
            raise SystemExit('人物数上限60人を超えるため追加しません')
        updated={**count,'personaCount':previous+len(pending)}
        actions.append({'Put':{'TableName':args.table,'Item':{k:encode(v) for k,v in updated.items()},
            'ConditionExpression':'personaCount = :previous',
            'ExpressionAttributeValues':{':previous':encode(previous)}}})
        session.client('dynamodb').transact_write_items(TransactItems=actions)
        print('人物数上限60人の条件内で追加しました:',len(pending),'人')

if __name__=='__main__':main()
