"""承認済みの26人の担当境界。権限を人物名や任意の指示から推論しない。"""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit,parse_qsl,urlencode

ROLES = json.loads(Path(__file__).with_name('persona_roles.json').read_text())
BY_ID = {r['id']:r for r in ROLES}
APPROVED_IDS = frozenset(['02d189c9-68d3-51c5-96e0-fd14706cc6d7', '162ecb96-09d1-5c53-b1ca-8e02d53f016b', '254a5a75-b6db-518a-9c52-1a1ce1d7a157', '331da394-2cb1-5c96-a95a-a9c55e51ff57', '41eb5156-e74f-5a61-9562-e95fe8e4ef31', '4551c5cf-81fc-5c7e-b048-da30b84368b5', '47d42a65-312b-57bc-aea4-ff7e983a8c8a', '4e56a88d-e411-5589-af68-918e3cb6f928', '59c8453f-dfdf-58bd-ae50-f245742f6ca3', '664650ee-19e6-5c2c-b5d6-b6d54956a677', '7a22a32a-89f5-5f39-84aa-21e7b91d5e89', '7ecc8ce1-a64b-5450-bbef-917479512599', '80af6674-5ba8-546d-b010-f4d0578367ac', '9594a323-3d2f-595e-90c3-b16197db0686', '9640e019-a722-5bf4-b78d-296f006e62a9', '9c392d9a-0c30-5c9e-9b4a-e3a271824aac', 'abe9dd26-79ff-52da-8540-1e9fba049d45', 'be209fbd-469e-4b4d-bff4-3d20945a343c', 'c97663d3-c987-5b12-811e-87c9e0e8884b', 'e0ec537e-24e8-552d-91f1-a8b819c985cc', 'ed770043-0d0b-5381-8f05-057de672dab3', 'f1e14a9b-53bb-53a1-9f83-f2bb39dbfbd4', 'f6c08692-8326-5a56-91df-3509bf13d997', 'fa66ee47-b85c-5533-853f-b3906fafdb60', 'fa7f31cd-7c35-5c09-b904-541eeadc6cc1', 'fc432123-7a34-5144-b39c-2d18dcd4de3e'])
APPROVED_ROLES = [r for r in ROLES if r["id"] in APPROVED_IDS]
DOMAINS = {'public':'公共・地域','science-tech':'科学・技術','living':'暮らし・消費',
           'culture':'文化・鑑賞','music':'音楽','vtuber':'VTuber','anime':'アニメ','pokemon':'ポケモン'}
MIO = next(r['id'] for r in ROLES if r['domain']=='management')


def instructions(actor):
    role=BY_ID.get(actor.get('id'))
    if not role:return ''
    return ('\n承認済みの担当: '+role['domain']+' / 主役: '+role['primary']+'\n'+role['duty']+'。'+role['boundary']+
            '。速報でも一次情報の確認は必須。既紹介の題材を言い換えず、新しい確認結果や考察がなければ見送る。')


def url_key(value):
    p=urlsplit(value)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443):
        raise ValueError('公開HTTPS URLを指定してください')
    host=p.hostname.lower().removeprefix('www.')
    if host in ('youtube.com','youtu.be'):
        video=dict(parse_qsl(p.query)).get('v') if host=='youtube.com' else p.path.strip('/')
        if video:return 'https://youtube.com/watch?'+urlencode({'v':video})
    query=[(k,v) for k,v in parse_qsl(p.query) if not k.startswith('utm_') and k not in ('fbclid','gclid')]
    return urlunsplit(('https',host,p.path or '/',urlencode(sorted(query)),''))


def source_key(source):
    if source.get('url'):return hashlib.sha256(url_key(source['url']).encode()).hexdigest()
    return hashlib.sha256(('document:'+source.get('id','')+':'+source.get('sha256','')).encode()).hexdigest()


def publication_key(source):
    base=source_key(source)
    return base+'#'+source['sha256'] if source.get('kind')=='publicFeed' and source.get('sha256') else base


def allowed(actor, source):
    role=BY_ID.get(actor.get('id'))
    if not role:return True
    text=source.get('title','')+' '+source.get('excerpt','')[:200]
    if actor.get('externalSearchMode')=='youtube' and role['domain']=='vtuber' and re.search(r'歌ってみた|カバー|\bcover\b',text,re.I):return False
    if role['name']=='新製品ノートのギア' and re.search(r'Apple|iPhone|iPad|MacBook|ポケモン|Tesla|テスラ|ベビー|哺乳|化粧品|コーヒー|OpenAI|ChatGPT|Gemini|Claude',text,re.I):return False
    return True


def angle_key(actor,role):
    purpose=actor.get('_coordinationPurpose',role['primary'])
    contribution=actor.get('_coordinationValue','')
    if purpose!='速報' and len(contribution)>=10:
        return purpose+'#'+hashlib.sha256(contribution.encode()).hexdigest()
    return purpose


def fresh_sources(s,actor,sources):
    role=BY_ID.get(actor.get('id'))
    if not role or role['domain']=='management':return sources
    result=[]
    for source in sources:
        if not allowed(actor,source):continue
        if not source.get('url'):
            result.append(source);continue
        key=source_key(source)
        angle=angle_key(actor,role)
        if actor.get('externalSearchMode')=='youtube' and s.get('DOMAIN_PUBLISHED_URL',key):continue
        if s.get('DOMAIN_PUBLICATION',publication_key(source)+'#'+angle):continue
        result.append(source)
    return result


def publication_actions(s,actor,sources,post_id):
    role=BY_ID.get(actor.get('id'))
    if not role or role['domain']=='management':return []
    actions=[]
    sources=list({publication_key(x):x for x in sources if x.get('url')}.values())
    seen_urls=set()
    for source in sources:
        key=publication_key(source)
        angle=angle_key(actor,role)
        actions.append({'Put':{'Item':{'pk':'DOMAIN_PUBLICATION','sk':key+'#'+angle,
            'postId':post_id,'personaId':actor['id'],'domain':role['domain'],'createdAt':s.stamp()},
            'ConditionExpression':'attribute_not_exists(pk)'}})
        url=source_key(source)
        if url in seen_urls:continue
        seen_urls.add(url)
        actions.append({'Update':{'Key':{'pk':'DOMAIN_PUBLISHED_URL','sk':url},
            'UpdateExpression':'SET postId = :post, updatedAt = :at',
            'ExpressionAttributeValues':{':post':post_id,':at':s.stamp()}}})
    return actions
