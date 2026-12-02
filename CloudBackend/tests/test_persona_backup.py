from domain import MAX_PERSONAS
import copy
import json
import unittest
import uuid
from unittest.mock import patch
from moto import mock_aws
import test_backend as fixture
import service
import persona_backup


@mock_aws
class PersonaBackupTests(unittest.TestCase):
    setUp = fixture.BackendTests.setUp
    tearDown = fixture.BackendTests.tearDown
    request = fixture.BackendTests.request
    app_request = fixture.BackendTests.app_request

    def create(self, name="凪", identity=None):
        identity = identity or str(uuid.uuid4())
        value = {"name": name, "instructions": "静かに考える", "topics": "開発", "enabled": True, "revision": 0}
        self.assertEqual(self.request("PUT", "/v1/personas/" + identity, value)[0], 200)
        return identity

    def test_image_selection_settings_export_and_restore(self):
        identity = self.create()
        current = self.request('GET', '/v1/personas/' + identity)[1]
        status, _ = self.request('PUT', '/v1/personas/' + identity, {**current,
            'imageSelectionPolicy': 'artwork', 'imageSelectionInstructions': '作品そのものだけ'})
        self.assertEqual(status, 200)
        current = self.request('GET', '/v1/personas/' + identity)[1]
        exported = persona_backup.canonical({k: v for k, v in current.items() if k in persona_backup.FIELDS})
        self.assertEqual(exported['imageSelectionPolicy'], 'artwork')
        self.assertEqual(exported['imageSelectionInstructions'], '作品そのものだけ')

    def snapshot(self):
        status, value = self.request("GET", "/v1/persona-settings/export")
        self.assertEqual(status, 200)
        return value

    def preview(self, backup):
        status, value = self.request("POST", "/v1/persona-settings/preview", {"backup": backup})
        self.assertEqual(status, 200, value)
        return value

    def confirm(self, backup, preview):
        return self.request("POST", "/v1/persona-settings/restore",
                            {"backup": backup, "confirmation": {"digest": preview["digest"], "revisions": preview["revisions"]}})

    def test_persona_restore_capacity_boundary(self):
        self.create()
        backup = self.snapshot()
        template = backup['personas'][0]
        backup['personas'] = [{**template, 'id': str(uuid.uuid4())} for _ in range(MAX_PERSONAS - 1)]
        preview = self.preview(backup)
        self.assertEqual(preview['totalAfter'], MAX_PERSONAS)
        backup['personas'].append({**template, 'id': str(uuid.uuid4())})
        self.assertEqual(self.request('POST', '/v1/persona-settings/preview', {'backup': backup})[0], 400)

    def test_export_excludes_operational_values_and_empty_restore_is_noop(self):
        identity = self.create()
        self.table.update_item(Key={"pk":"PERSONAS","sk":identity},
                               UpdateExpression="SET privateToken = :v", ExpressionAttributeValues={":v":"private-value"})
        self.table.put_item(Item={"pk":"PERSONA_FOLLOWS","sk":identity,"following":True})
        backup = self.snapshot()
        self.assertNotIn("private-value", json.dumps(backup))
        self.assertNotIn("revision", backup["personas"][0])
        preview = self.preview(backup)
        self.assertEqual(preview["unchanged"], 1)
        with patch.object(service, "transaction") as transaction:
            self.assertEqual(self.confirm(backup, preview)[0], 200)
            transaction.assert_not_called()
        self.assertTrue(service.get("PERSONA_FOLLOWS", identity)["following"])
        self.assertEqual(service.get("PERSONAS", identity)["revision"], 1)

    def test_preview_then_atomic_merge_preserves_unlisted_people_and_follows(self):
        first, untouched = self.create(), self.create("残す人物")
        self.table.put_item(Item={"pk":"PERSONA_FOLLOWS","sk":first,"following":True})
        backup = self.snapshot()
        existing = next(p for p in backup["personas"] if p["id"] == first)
        existing["name"] = "復元する名前"
        new = copy.deepcopy(existing)
        new["id"], new["name"] = str(uuid.uuid4()), "新規"
        backup["personas"] = [existing, new]
        preview = self.preview(backup)
        self.assertEqual((preview["updated"], preview["created"]), (1, 1))
        self.assertEqual(service.get("PERSONAS", first)["name"], "凪")
        self.assertIsNone(service.get("PERSONAS", new["id"]))
        self.assertEqual(self.confirm(backup, preview)[0], 200)
        self.assertEqual(service.get("PERSONAS", first)["name"], "復元する名前")
        self.assertEqual(service.get("PERSONAS", untouched)["name"], "残す人物")
        self.assertEqual(service.get("SYSTEM", "PERSONA_COUNT")["personaCount"], 3)
        self.assertTrue(service.get("PERSONA_FOLLOWS", first)["following"])
        self.assertIsNone(service.get("PERSONA_FOLLOWS", new["id"]))
        self.assertEqual(service.query("POSTS")[0], [])

    def test_changed_file_or_revision_requires_new_preview(self):
        identity = self.create()
        backup = self.snapshot()
        backup["personas"][0]["name"] = "変更"
        preview = self.preview(backup)
        changed = copy.deepcopy(backup)
        changed["personas"][0]["name"] = "別の変更"
        self.assertEqual(self.confirm(changed, preview)[0], 400)
        self.table.update_item(Key={"pk":"PERSONAS","sk":identity},
                               UpdateExpression="SET revision = :r", ExpressionAttributeValues={":r":2})
        self.assertEqual(self.confirm(backup, preview)[0], 400)
        self.assertEqual(service.get("PERSONAS", identity)["name"], "凪")

    def test_conflict_during_apply_rolls_back_every_person_and_count(self):
        identity = self.create()
        backup = self.snapshot()
        backup["personas"][0]["name"] = "変更"
        new = copy.deepcopy(backup["personas"][0])
        new["id"] = str(uuid.uuid4())
        backup["personas"].append(new)
        preview = self.preview(backup)
        transaction = service.transaction
        def race(actions):
            self.table.update_item(Key={"pk":"PERSONAS","sk":identity},
                                   UpdateExpression="SET revision = :r", ExpressionAttributeValues={":r":2})
            transaction(actions)
        with patch.object(service, "transaction", side_effect=race):
            self.assertEqual(self.confirm(backup, preview)[0], 409)
        self.assertEqual(service.get("PERSONAS", identity)["name"], "凪")
        self.assertIsNone(service.get("PERSONAS", new["id"]))
        self.assertEqual(service.get("SYSTEM", "PERSONA_COUNT")["personaCount"], 1)

    def test_bad_versions_duplicates_fields_documents_archive_and_limits_are_rejected(self):
        self.create()
        backup = self.snapshot()
        invalids = []
        for field, value in [("version",2), ("version",True), ("format","other")]:
            candidate=copy.deepcopy(backup);candidate[field]=value;invalids.append(candidate)
        candidate=copy.deepcopy(backup);candidate["personas"]*=2;invalids.append(candidate)
        for field,value in [("apiKey","secret"),("imageCount",5),("id","invalid"),
                            ("documentIds",[str(uuid.uuid4())]),("archive",json.dumps({"persona":{"id":str(uuid.uuid4())}}))]:
            candidate=copy.deepcopy(backup);candidate["personas"][0][field]=value;invalids.append(candidate)
        candidate=copy.deepcopy(backup)
        candidate["personas"][0]["archive"]=json.dumps({"persona":{"id":candidate["personas"][0]["id"]},"configuration":{"apiKey":"secret"}})
        invalids.append(candidate)
        for candidate in invalids:
            self.assertEqual(self.request("POST","/v1/persona-settings/preview",{"backup":candidate})[0],400)
        self.assertEqual(self.request("POST","/v1/persona-settings/restore",{"backup":backup})[0],400)
        self.assertEqual(service.get("SYSTEM","PERSONA_COUNT")["personaCount"],1)

    def test_backup_post_methods_are_allowed_only_for_admin_origin_and_scope(self):
        from template import template
        resources = template()["Resources"]
        cors = resources["Api"]["Properties"]["CorsConfiguration"]
        self.assertIn("POST", cors["AllowMethods"])
        self.assertEqual(len(cors["AllowOrigins"]), 1)
        self.assertNotIn("*", cors["AllowOrigins"])
        self.assertEqual(resources["Route"]["Properties"]["AuthorizationScopes"], ["secondbrain/admin"])

    def test_backup_requires_admin_and_owner(self):
        for method,path in [("GET","/v1/persona-settings/export"),("POST","/v1/persona-settings/preview"),
                            ("POST","/v1/persona-settings/restore")]:
            self.assertEqual(self.app_request(method,path,{},scope="secondbrain/app")[0],403)
            self.assertEqual(self.app_request(method,path,{},scope="secondbrain/notes")[0],403)
            self.assertEqual(self.request(method,path,{},subject="other-owner")[0],403)
        self.assertEqual(self.request("PUT","/v1/persona-settings/export",{})[0],400)
