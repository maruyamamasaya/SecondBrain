"""管理用ペルソナ設定JSON。確認と適用を分け、対象外の人物やフォローを変更しない。"""
import base64
import hashlib
import json
import unicodedata
import uuid
from decimal import Decimal
import persona_assets
from domain import MAX_PERSONAS, Invalid, persona, source_settings, text

FORMAT = "secondbrain-persona-settings"
VERSION = 1
MAX_BYTES = 3_000_000
OPTIONAL = {"headerTemplateId", "displayTitle", "introduction", "generateImages", "imageCount", "accountRole",
            "groupId", "newsEntities", "publicFeedSourceIds", "archive"}
FIELDS = {"id", "name", "instructions", "topics", "enabled", "documentIds", "externalSearchEnabled",
          "externalSearchTopics", "externalSearchDomains", "externalSearchMode", "youtubeSettings", "imageSelectionPolicy", "imageSelectionInstructions"} | OPTIONAL
SECRET_KEYS = {"apikey", "accesstoken", "refreshtoken", "password", "secretkey", "clientsecret", "authorization"}


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def no_credentials(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).replace("_", "").replace("-", "").lower() in SECRET_KEYS:
                raise Invalid("認証情報を含む設定は書き出し・復元できません")
            no_credentials(item)
    elif isinstance(value, list):
        for item in value:
            no_credentials(item)


def canonical(value):
    if not isinstance(value, dict) or set(value) - FIELDS:
        raise Invalid("ペルソナ設定に未対応の項目があります")
    try:
        identity = str(uuid.UUID(value["id"]))
    except (ValueError, TypeError, KeyError, AttributeError):
        raise Invalid("ペルソナIDを確認してください") from None
    result = {"id": identity, **persona(value), **source_settings(value)}
    if "headerTemplateId" in value:
        import persona_headers
        result["headerTemplateId"] = persona_headers.validate(value["headerTemplateId"])
    for field, label, maximum in (("displayTitle", "肩書き", 10), ("introduction", "紹介文", 18)):
        if field in value:
            content = text(value[field], label, maximum)
            if any(unicodedata.category(c).startswith("C") for c in content):
                raise Invalid(label + "に制御文字は使用できません")
            result[field] = content
    enabled, count = value.get("generateImages", True), value.get("imageCount", 1)
    if type(enabled) is not bool or type(count) is not int or not 1 <= count <= 4:
        raise Invalid("生成画像はオン・オフと1〜4枚で指定してください")
    result.update(generateImages=enabled, imageCount=count)
    if "accountRole" in value:
        if value["accountRole"] not in ("groupOfficial", "individual", "editorial", "bot"):
            raise Invalid("アカウントの役割を確認してください")
        result["accountRole"] = value["accountRole"]
    if "groupId" in value:
        try:
            result["groupId"] = str(uuid.UUID(value["groupId"]))
        except (ValueError, TypeError, AttributeError):
            raise Invalid("グループIDを確認してください") from None
    for field in ("newsEntities", "publicFeedSourceIds"):
        if field in value:
            items = value[field]
            if not isinstance(items, list) or len(items) > 50 or any(not isinstance(v, str) or not v or len(v) > 100 for v in items):
                raise Invalid("ニュース・公開情報の参照設定を確認してください")
            result[field] = sorted(set(items))
    if "archive" in value:
        archive = value["archive"]
        if not isinstance(archive, str) or len(archive.encode()) > 180_000:
            raise Invalid("人物の詳細設定は180KB以下にしてください")
        try:
            parsed = json.loads(archive)
            if not isinstance(parsed, dict) or str(parsed["persona"]["id"]).lower() != identity:
                raise ValueError()
        except (ValueError, KeyError, TypeError):
            raise Invalid("詳細設定の人物IDが一致しません") from None
        no_credentials(parsed)
        result["archive"] = json.dumps(parsed, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return result


def project(item):
    return canonical(json.loads(json.dumps({k: v for k, v in item.items() if k in FIELDS}, default=lambda v: int(v) if isinstance(v, Decimal) else str(v))))


def export(s):
    snapshot = {"format": FORMAT, "version": VERSION, "exportedAt": s.stamp(),
                "personas": [project(persona_assets.legacy(s, p)) for p in sorted(s.catalog("PERSONAS"), key=lambda p: p["id"])]}
    if len(encoded(snapshot)) > MAX_BYTES:
        raise Invalid("書き出しは合計3MB以下にしてください")
    return snapshot


def parse_request(event):
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw, validate=True).decode()
    if len(raw.encode()) > MAX_BYTES + 100_000:
        raise Invalid("復元ファイルは3MB以下にしてください")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise Invalid("JSONオブジェクトを指定してください")
    return value


def plan(s, snapshot):
    if not isinstance(snapshot, dict) or set(snapshot) - {"format", "version", "exportedAt", "personas"}:
        raise Invalid("管理画面用のJSON形式を確認してください")
    if snapshot.get("format") != FORMAT or type(snapshot.get("version")) is not int or snapshot["version"] != VERSION:
        raise Invalid("未対応のJSON形式・バージョンです。管理画面から書き出したJSONを指定してください")
    entries = snapshot.get("personas")
    if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_PERSONAS or len(encoded(snapshot)) > MAX_BYTES:
        raise Invalid(f"復元は1〜{MAX_PERSONAS}人・合計3MB以下で指定してください")
    configs = [canonical(p) for p in entries]
    ids = [p["id"] for p in configs]
    if len(set(ids)) != len(ids):
        raise Invalid("人物IDが重複しています")
    current = {p["id"]: p for p in s.catalog("PERSONAS")}
    if len(set(current) | set(ids)) > MAX_PERSONAS:
        raise Invalid(f"復元後のペルソナは{MAX_PERSONAS}人までです")
    available = {d["id"] for d in s.catalog("DOCUMENTS")}
    all_ids = set(current) | set(ids)
    revisions, rows, items = {}, [], []
    for config in configs:
        identity = config["id"]
        old = current.get(identity)
        previous = project(persona_assets.legacy(s, old)) if old else {}
        if set(config["documentIds"]) - available - set(previous.get("documentIds", [])):
            raise Invalid(config["name"] + "の参照資料がありません。資料を先に登録してください")
        if config.get("groupId") and config["groupId"] not in all_ids:
            raise Invalid(config["name"] + "の所属グループがありません")
        differences = [{"field": k, "before": previous.get(k), "after": config.get(k)}
                       for k in sorted(set(previous) | set(config)) if previous.get(k) != config.get(k)]
        revision = int(old["revision"]) if old else 0
        revisions[identity] = revision
        action = "create" if not old else "update" if differences else "unchanged"
        rows.append({"id": identity, "name": config["name"], "action": action, "changes": differences})
        items.append((config, old, action))
    # 差分画面にはアイコンのbase64を並べず、画像のhashと詳細設定を表示する。
    for row in rows:
        for change in row["changes"]:
            if change["field"] == "archive":
                for side in ("before", "after"):
                    if change[side] is not None:
                        parsed = json.loads(change[side])
                        identity_data = parsed.get("persona", {})
                        if isinstance(identity_data, dict) and isinstance(identity_data.get("iconData"), str):
                            data = identity_data["iconData"]
                            identity_data["iconData"] = {"encodedBytes": len(data), "sha256": hashlib.sha256(data.encode()).hexdigest()}
                        change[side] = parsed
    if len(encoded(rows)) > MAX_BYTES:
        raise Invalid("差分が大きすぎます。少人数に分けて確認してください")
    digest = hashlib.sha256(encoded(snapshot)).hexdigest()
    return {"digest": digest, "revisions": revisions, "rows": rows,
            "created": sum(r["action"] == "create" for r in rows),
            "updated": sum(r["action"] == "update" for r in rows),
            "unchanged": sum(r["action"] == "unchanged" for r in rows),
            "totalAfter": len(set(current) | set(ids))}, items, current


def restore(s, request):
    preview, items, current = plan(s, request.get("backup"))
    confirmation = request.get("confirmation")
    if not isinstance(confirmation, dict) or confirmation.get("digest") != preview["digest"] or confirmation.get("revisions") != preview["revisions"]:
        raise Invalid("確認後に設定またはファイルが変わりました。もう一度変更内容を確認してください")
    actions = []
    if not preview["created"] and not preview["updated"]:
        return {k: preview[k] for k in ("created", "updated", "unchanged")}
    now = s.stamp()
    for config, old, action in items:
        key = {"pk": "PERSONAS", "sk": config["id"]}
        condition = "revision = :r" if old else "attribute_not_exists(pk)"
        expressions = {"ExpressionAttributeValues": {":r": old["revision"]}} if old else {}
        if action == "unchanged":
            actions.append({"ConditionCheck": {"Key": key, "ConditionExpression": condition, **expressions}})
        else:
            # 書き出し対象以外の運用値・既存メタデータは保持する。
            updated = {**(old or {}), **key, **config, "revision": (int(old["revision"]) if old else 0) + 1, "updatedAt": now}
            updated.pop("icon", None)
            for field in OPTIONAL - set(config):
                updated.pop(field, None)
            actions.append({"Put": {"Item": updated, "ConditionExpression": condition, **expressions}})
    if preview["created"]:
        count = s.get("SYSTEM", "PERSONA_COUNT")
        previous_count = int(count.get("personaCount", 0)) if count else 0
        if previous_count != len(current):
            raise Invalid("人物件数の整合を確認できません。復元を中止しました")
        actions.append({"Update": {"Key": {"pk": "SYSTEM", "sk": "PERSONA_COUNT"},
            "UpdateExpression": "SET personaCount = :next",
            "ConditionExpression": "personaCount = :previous" if count else "attribute_not_exists(pk)",
            "ExpressionAttributeValues": {":next": preview["totalAfter"], **({":previous": previous_count} if count else {})}}})
    actions.append({"Put": {"Item": {"pk": "AUDIT", "sk": now + "#" + str(uuid.uuid4()),
        "action": "persona-settings.restored",
        "target": "新規 " + str(preview["created"]) + "人・上書き " + str(preview["updated"]) + "人",
        "expiresAt": int(s.datetime.now(s.timezone.utc).timestamp()) + 90 * 86400}}})
    s.transaction(actions)
    return {k: preview[k] for k in ("created", "updated", "unchanged")}


def route(s, method, path, event):
    if method == "GET" and path == "/v1/persona-settings/export":
        return export(s)
    if method == "POST" and path == "/v1/persona-settings/preview":
        return plan(s, parse_request(event).get("backup"))[0]
    if method == "POST" and path == "/v1/persona-settings/restore":
        return restore(s, parse_request(event))
    raise Invalid("対応していないAPIです")
