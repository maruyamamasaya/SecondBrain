"""人物アイコンを非公開S3へ分離する。GETでは移行・設定変更を行わない。"""
import base64
import copy
import hashlib
import json
import os
import re
import uuid
from domain import Invalid

MAX_ICON_BYTES = 256 * 1024
BATCH_SIZE = 20


def icon_bytes(item):
    archive = json.loads(item.get("archive") or "{}")
    actor = archive.get("persona", {})
    encoded = actor.get("iconData")
    if not encoded or actor.get("iconMIMEType") != "image/jpeg":
        return None
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as exc:
        raise Invalid("AIアイコンの画像形式を確認してください") from exc
    if not 3 <= len(data) <= MAX_ICON_BYTES or not data.startswith(b"\xff\xd8\xff"):
        raise Invalid("AIアイコンは256KB以下のJPEGを指定してください")
    return data


def metadata(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "byteCount": len(data), "mimeType": "image/jpeg"}


def key(identity, sha):
    identity = str(uuid.UUID(identity))
    if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{64}", sha):
        raise Invalid("アイコンのhashが不正です")
    return f"persona-icons/{identity}/{sha}.jpg"


def without_inline(item):
    value = copy.deepcopy(item)
    if value.get("archive") and (value.get("icon") or icon_bytes(value) is not None):
        archive = json.loads(value["archive"])
        actor = archive.get("persona", {})
        actor.pop("iconData", None)
        actor.pop("iconMIMEType", None)
        value["archive"] = json.dumps(archive, ensure_ascii=False, separators=(",", ":"))
    return value


def externalize(s, item):
    data = icon_bytes(item)
    if data is None:
        return item
    info = metadata(data)
    target = key(item["sk"], info["sha256"])
    client = s.services()[1]
    bucket = os.environ["DOCUMENT_BUCKET"]
    # Immutable content-addressed key; retries/restore do not create duplicate object versions.
    from botocore.exceptions import ClientError
    expected_checksum = base64.b64encode(hashlib.sha256(data).digest()).decode()
    def verified(head):
        if head.get("ContentLength") != len(data) or head.get("Metadata", {}).get("sha256") != info["sha256"]:
            return False
        if head.get("ChecksumSHA256") is not None:
            return head["ChecksumSHA256"] == expected_checksum
        # Objects/clients without a returned SHA checksum are verified from their actual bytes.
        saved = client.get_object(Bucket=bucket, Key=target)["Body"].read(MAX_ICON_BYTES + 1)
        return saved == data
    try:
        head = client.head_object(Bucket=bucket, Key=target, ChecksumMode="ENABLED")
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") not in ("404", "NoSuchKey", "NotFound"):
            raise
        head = {}
    if not verified(head):
        client.put_object(Bucket=bucket, Key=target, Body=data, ContentType="image/jpeg",
                          ServerSideEncryption="AES256", Metadata={"sha256": info["sha256"]}, ChecksumSHA256=expected_checksum)
        head = client.head_object(Bucket=bucket, Key=target, ChecksumMode="ENABLED")
    if not verified(head):
        raise Invalid("S3のアイコン保存を確認できませんでした")
    return {**without_inline(item), "icon": info}


def info(item):
    if item.get("icon"):
        return item["icon"]
    data = icon_bytes(item)
    return metadata(data) if data is not None else None


def sync_token(item):
    value = without_inline(item)
    value["icon"] = info(item)
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def wire(s, item):
    result = s.public(without_inline(item))
    result["icon"] = info(item)
    result["syncToken"] = sync_token(item)
    return result


def payload(s, item, expected):
    current = info(item)
    if not current or current["sha256"] != expected:
        raise Invalid("アイコンが更新されました。AI設定を再取得してください")
    data = icon_bytes(item)
    if data is None:
        response = s.services()[1].get_object(Bucket=os.environ["DOCUMENT_BUCKET"], Key=key(item["sk"], expected))
        data = response["Body"].read(MAX_ICON_BYTES + 1)
    if len(data) > MAX_ICON_BYTES or metadata(data) != current:
        raise Invalid("AIアイコンの整合性を確認できませんでした")
    return {**current, "jpeg": base64.b64encode(data).decode()}


def legacy(s, item):
    """Old detail clients and settings backups keep their existing archive format."""
    value = copy.deepcopy(item)
    if value.get("icon") and value.get("archive"):
        image = payload(s, value, value["icon"]["sha256"])
        archive = json.loads(value["archive"])
        archive["persona"]["iconData"] = image["jpeg"]
        archive["persona"]["iconMIMEType"] = "image/jpeg"
        value["archive"] = json.dumps(archive, ensure_ascii=False, separators=(",", ":"))
    return value


def listing(s, params):
    if params.get("sync") == "1":
        return {"protocolVersion": 1, "items": [{"id": p["id"], "revision": p["revision"], "icon": info(p), "syncToken": sync_token(p)}
                for p in s.catalog("PERSONAS")]}
    if "ids" in params:
        raw = params["ids"].split(",")
        if not 1 <= len(raw) <= BATCH_SIZE or len(set(raw)) != len(raw):
            raise Invalid("AIの一括取得は重複なしの1〜20人で指定してください")
        identities = [str(uuid.UUID(v)) for v in raw]
        if len(set(identities)) != len(identities):
            raise Invalid("AIの指定が重複しています")
        import boto3
        table_name = os.environ["TABLE_NAME"]
        result = boto3.resource("dynamodb").batch_get_item(RequestItems={table_name: {
            "Keys": [{"pk": "PERSONAS", "sk": identity} for identity in identities], "ConsistentRead": True}})
        if result.get("UnprocessedKeys"):
            raise Invalid("AI設定の一部を取得できませんでした。もう一度同期してください")
        return {"protocolVersion": 1, "items": [wire(s, p) for p in result.get("Responses", {}).get(table_name, [])]}
    return None


def migrate(s, request):
    ids = request.get("ids")
    apply = request.get("apply", False)
    if not isinstance(ids, list) or not 1 <= len(ids) <= 10 or not all(isinstance(v, str) for v in ids) or len(set(ids)) != len(ids) or type(apply) is not bool:
        raise Invalid("移行対象は重複なしの1〜10人、applyは真偽値で指定してください")
    ids = [str(uuid.UUID(raw)) for raw in ids]
    if len(set(ids)) != len(ids):
        raise Invalid("移行対象のAIが重複しています")
    rows = []
    for identity in ids:
        old = s.get("PERSONAS", identity)
        if not old:
            raise Invalid("移行対象のAIがありません")
        data = icon_bytes(old)
        row = {"id": identity, "revision": old["revision"], "needsMigration": data is not None}
        if data is not None:
            row["icon"] = metadata(data)
            if apply:
                updated = {**old, "revision": int(old["revision"]) + 1, "updatedAt": s.stamp()}
                updated = externalize(s, updated)
                s.transaction([{"Put": {"Item": updated, "ConditionExpression": "revision = :r",
                                         "ExpressionAttributeValues": {":r": old["revision"]}}}])
                row["revision"] = updated["revision"]
        rows.append(row)
    return {"applied": apply, "items": rows}
