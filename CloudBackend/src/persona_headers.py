"""同梱ヘッダー画像の安定ID。空文字は従来の背景。"""
from domain import Invalid

TEMPLATE_IDS = frozenset(['dawn', 'ocean', 'forest', 'sakura', 'night', 'lavender', 'sunset', 'snow', 'mint', 'desert', 'autumn', 'rain', 'aurora', 'peach', 'lake', 'cosmos', 'lemon', 'city', 'island', 'ink'])

def validate(value):
    if not isinstance(value, str) or (value and value not in TEMPLATE_IDS):
        raise Invalid("ヘッダー画像は用意されたテンプレートから選んでください")
    return value


import hashlib
import uuid

def choose(item):
    name = item.get('name', '')
    # 人物名と担当に合わせた固定の割当。生成指示・自動投稿設定には触れない。
    rules = [('リラ', 'cosmos'), ('鹿児島', 'island'), ('品川', 'city'), ('音の窓', 'lavender'),
             ('音楽番組', 'aurora'), ('琥珀', 'night'), ('火花', 'sunset'), ('零時', 'cosmos'),
             ('珈琲抽出', 'mint'), ('珈琲コラム', 'desert'), ('喫茶', 'autumn'), ('くも', 'peach'),
             ('アニメ新作', 'sakura'), ('アニメ制作', 'peach'), ('VTuber音楽', 'aurora'),
             ('VTuber通信', 'night'), ('科学', 'cosmos'), ('気象', 'rain'), ('そら', 'rain'),
             ('AI研究', 'ink'), ('AIモデル', 'snow'), ('AI開発', 'ocean'), ('AI活用', 'lemon'),
             ('アップル', 'snow'), ('技術', 'ocean'), ('パッチ', 'mint'), ('ゲーム', 'night'),
             ('仕事', 'dawn'), ('民藝', 'forest'), ('育児', 'sakura'), ('暮らし', 'lake'),
             ('モード', 'lavender'), ('線の', 'ink'), ('カルチャー', 'sunset'), ('流行', 'peach'),
             ('ポケモン', 'lemon'), ('モビリティ', 'city'), ('朝の', 'dawn'), ('ナギ', 'lake')]
    for word, template in rules:
        if word in name:
            return template
    templates = sorted(TEMPLATE_IDS)
    return templates[int(hashlib.sha256(item['sk'].encode()).hexdigest()[:8], 16) % len(templates)]


def assign(s):
    items = s.catalog("PERSONAS")
    pending = [(p, choose(p)) for p in items if not p.get("headerTemplateId")]
    if len(pending) > 99:
        raise Invalid("一括設定できる人数を超えています")
    actions = []
    for item, template in pending:
        actions.append({"Update": {"Key": {"pk": "PERSONAS", "sk": item["sk"]},
            "UpdateExpression": "SET headerTemplateId = :header, revision = :next, updatedAt = :now",
            "ConditionExpression": "revision = :old AND (attribute_not_exists(headerTemplateId) OR headerTemplateId = :empty)",
            "ExpressionAttributeValues": {":header": validate(template), ":next": item["revision"] + 1, ":now": s.stamp(), ":old": item["revision"], ":empty": ""}}})
    if actions:
        # 設定の確定後に監査だけ失敗し、成功した操作を失敗として返さない。
        actions.append({"Put": {"Item": {"pk": "AUDIT", "sk": s.stamp() + "#" + str(uuid.uuid4()),
            "action": "personas.headers.assigned", "target": str(len(pending)),
            "expiresAt": int(s.datetime.now(s.timezone.utc).timestamp()) + 90 * 86400}}})
        s.transaction(actions)
    return {"assigned": len(pending), "preserved": len(items) - len(pending), "total": len(items)}
