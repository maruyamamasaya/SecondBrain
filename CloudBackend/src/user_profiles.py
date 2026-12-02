"""単一所有者の接続内で選ぶ@プロフィール。本人認証・所有者境界はservice.apiが担当。"""
import base64
import copy
import hashlib
import json
import re
import uuid
from domain import Invalid, text

LEGACY_ID = '00000000-0000-0000-0000-000000000001'


def handle(value):
    if not isinstance(value, str):
        raise Invalid('@IDを入力してください')
    value = value.strip().removeprefix('@').lower()
    if not re.fullmatch(r'[a-z0-9_]{3,30}', value):
        raise Invalid('@IDは半角英数字と_で3〜30文字にしてください')
    return value


def resolve(s, value):
    try:
        identity = str(uuid.UUID(value))
    except (ValueError, TypeError, AttributeError):
        identity = None
    link = s.get('USER_HANDLES', handle(value)) if identity is None else None
    profile = s.get('USER_PROFILES', identity or link['profileId']) if identity or link else None
    if not profile:
        raise Invalid('この@IDのプロフィールはありません')
    return profile


def wire(s, item, image=False):
    result = {k: item[k] for k in ('id', 'handle', 'displayName', 'revision', 'updatedAt', 'legacy', 'icon') if k in item}
    if image:
        result['iconJPEG'] = None
        if item.get('icon'):
            import persona_assets
            data = s.services()[1].get_object(Bucket=s.os.environ['DOCUMENT_BUCKET'],
                Key=persona_assets.key(item['id'], item['icon']['sha256']))['Body'].read(persona_assets.MAX_ICON_BYTES + 1)
            if persona_assets.metadata(data) != item['icon']:
                raise Invalid('プロフィール画像の整合性を確認できません')
            result['iconJPEG'] = base64.b64encode(data).decode()
    return result


def save(s, value, current=None):
    if not isinstance(value, dict) or set(value) - {'handle', 'displayName', 'iconJPEG', 'revision'}:
        raise Invalid('プロフィールの入力項目を確認してください')
    name = text(value.get('displayName'), '表示名', 40)
    target = handle(value.get('handle'))
    if any(ord(c) < 32 for c in name):
        raise Invalid('表示名に改行や制御文字は使えません')
    for actor in s.catalog('PERSONAS'):
        archive = json.loads(actor.get('archive') or '{}')
        if archive.get('persona', {}).get('handle', '').lower() == target:
            raise Invalid('この@IDはAIが使用しています')
    revision = value.get('revision')
    if type(revision) is not int or revision != (int(current['revision']) if current else 0):
        raise Invalid('プロフィールを再読み込みしてください')
    # 未登録の最初のプロフィールだけが従来の投稿・会話を引き継ぐ。
    bootstrap = s.get('SYSTEM', 'USER_PROFILE_BOOTSTRAP')
    identity = current['id'] if current else LEGACY_ID if not bootstrap else str(uuid.uuid4())
    image = value.get('iconJPEG')
    icon = None
    if image is not None:
        import persona_assets
        try:
            data = base64.b64decode(image, validate=True)
        except (ValueError, TypeError):
            raise Invalid('プロフィール画像の形式が不正です') from None
        if not 3 <= len(data) <= persona_assets.MAX_ICON_BYTES or not data.startswith(b'\xff\xd8\xff'):
            raise Invalid('プロフィール画像は256KB以下のJPEGにしてください')
        icon = persona_assets.metadata(data)
        s.services()[1].put_object(Bucket=s.os.environ['DOCUMENT_BUCKET'], Key=persona_assets.key(identity, icon['sha256']),
            Body=data, ContentType='image/jpeg', ServerSideEncryption='AES256', Metadata={'sha256': icon['sha256']})
    item = {'pk': 'USER_PROFILES', 'sk': identity, 'id': identity, 'handle': target, 'displayName': name,
            'revision': revision + 1, 'updatedAt': s.stamp(), 'legacy': bool(current.get('legacy')) if current else not bootstrap}
    if icon:
        item['icon'] = icon
    condition = {'ConditionExpression': 'revision = :r', 'ExpressionAttributeValues': {':r': revision}} if current else {'ConditionExpression': 'attribute_not_exists(pk)'}
    actions = [{'Put': {'Item': item, **condition}}]
    if not current or current['handle'] != target:
        actions.append({'Put': {'Item': {'pk': 'USER_HANDLES', 'sk': target, 'profileId': identity}, 'ConditionExpression': 'attribute_not_exists(pk)'}})
        if current:
            actions.append({'Delete': {'Key': {'pk': 'USER_HANDLES', 'sk': current['handle']},
                'ConditionExpression': 'profileId = :id', 'ExpressionAttributeValues': {':id': identity}}})
    if not current and not bootstrap:
        actions.append({'Put': {'Item': {'pk': 'SYSTEM', 'sk': 'USER_PROFILE_BOOTSTRAP', 'profileId': identity}, 'ConditionExpression': 'attribute_not_exists(pk)'}})
    s.transaction(actions)
    return wire(s, item, image=True)


def route(s, method, path, event):
    if path == '/v1/profiles':
        if method == 'GET':
            return {'items': [wire(s, p) for p in s.catalog('USER_PROFILES')]}
        if method == 'POST':
            return save(s, s.body(event))
    if path.startswith('/v1/profiles/'):
        current = resolve(s, path.rsplit('/', 1)[-1])
        if method == 'GET':
            return wire(s, current, image=True)
        if method == 'PUT':
            return save(s, s.body(event), current)
    raise PermissionError('このプロフィール操作には対応していません')


class ScopedTable:
    def __init__(self, table, scope):
        self.table, self.scope = table, scope

    def query(self, **kwargs):
        kwargs = copy.deepcopy(kwargs)
        if ':p' in kwargs.get('ExpressionAttributeValues', {}):
            kwargs['ExpressionAttributeValues'][':p'] = self.scope.partition(kwargs['ExpressionAttributeValues'][':p'])
        return self.table.query(**kwargs)

    def update_item(self, **kwargs):
        kwargs = copy.deepcopy(kwargs)
        kwargs['Key']['pk'] = self.scope.partition(kwargs['Key']['pk'])
        return self.table.update_item(**kwargs)

    def __getattr__(self, name):
        return getattr(self.table, name)


class Scope:
    """WORKSPACE_*だけをプロフィールUUIDで分離。AI設定や全体予算は共通。"""
    def __init__(self, service, profile):
        self.service, self.profile = service, profile
        self.profile_id = profile['id']

    def partition(self, pk):
        if pk == 'WORKSPACE_DAILY' or self.profile.get('legacy') or not (pk.startswith('WORKSPACE_') or pk == 'WORKSPACE_SEQUENCE'):
            return pk
        return 'USER#' + self.profile_id + '#' + pk

    def get(self, pk, sk):
        # SYSTEM/WORKSPACE_SEQUENCEは他のSYSTEM項目とは分離する。
        if pk == 'SYSTEM' and sk == 'WORKSPACE_SEQUENCE':
            return self.service.get(self.partition(sk), sk) if not self.profile.get('legacy') else self.service.get(pk, sk)
        return self.service.get(self.partition(pk), sk)

    def services(self):
        table, s3, secrets = self.service.services()
        return ScopedTable(table, self), s3, secrets

    def transaction(self, actions):
        actions = copy.deepcopy(actions)
        for action in actions:
            for data in action.values():
                key = data.get('Item', data.get('Key'))
                if key['pk'] == 'SYSTEM' and key['sk'] == 'WORKSPACE_SEQUENCE' and not self.profile.get('legacy'):
                    key['pk'] = self.partition(key['sk'])
                else:
                    key['pk'] = self.partition(key['pk'])
        return self.service.transaction(actions)

    @property
    def _generation_budget(self):
        return self.service._generation_budget

    @_generation_budget.setter
    def _generation_budget(self, value):
        self.service._generation_budget = value

    def __getattr__(self, name):
        return getattr(self.service, name)


def scope(s, event):
    value = (event.get('queryStringParameters') or {}).get('profile')
    if value:
        return Scope(s, resolve(s, value))
    # プロフィール導入後に旧クライアントから選択なしで別人として書き込ませない。
    bootstrap = s.get('SYSTEM', 'USER_PROFILE_BOOTSTRAP')
    if bootstrap:
        return Scope(s, s.get('USER_PROFILES', bootstrap['profileId']))
    return s
