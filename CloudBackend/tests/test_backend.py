import io
import json
import os
import sys
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "infra"))
import domain
import service
from template import template


class DomainTests(unittest.TestCase):
    def test_schedule_has_exactly_200_opportunities_and_jst_midnight(self):
        start = datetime(2026, 11, 18, 15, tzinfo=timezone.utc)
        attempts = 0
        slots = set()
        for tick in range(288):
            day, slot, due = domain.plan(start + timedelta(minutes=tick * 5), 200)
            self.assertEqual(day, "2026-11-19")
            slots.add(slot)
            if attempts < due:
                attempts += 1
        self.assertEqual(attempts, 200)
        self.assertEqual(len(slots), 288)
        self.assertEqual(domain.plan(start + timedelta(days=1), 200)[0], "2026-11-20")

    def test_accepts_daily_limit_300_and_preserves_lower_limits(self):
        for limit in [1, 200, 300]:
            self.assertEqual(domain.settings({"enabled": False, "dailyLimit": limit, "model": ""})["dailyLimit"], limit)

    def test_rejects_invalid_limit_boolean_and_path_traversal(self):
        for limit in [0, 301, True, "300"]:
            with self.assertRaises(domain.Invalid):
                domain.settings({"enabled": False, "dailyLimit": limit, "model": ""})
        for path in ["../secret.md", "/private/secret.md", "a/../../secret.md", "a\\..\\secret.md"]:
            with self.assertRaises(domain.Invalid):
                domain.document({"title": "資料", "sourcePath": path, "content": "本文"})

    def test_rejects_urls_long_posts_and_invalid_json(self):
        for value in ['{"body":"https://example.com"}', json.dumps({"body": "あ" * 4001}), "[]", "not-json"]:
            with self.assertRaises(domain.Invalid):
                domain.parse_generated(value)
        self.assertEqual(domain.parse_generated('{"body":""}'), "")

    def test_long_and_literary_posts_and_news_style(self):
        self.assertEqual(len(domain.parse_generated(json.dumps({"body": "あ" * 4000}))), 4000)
        artist = {"id": "art", "name": "ことば", "instructions": "読書と詩の作り手"}
        styles = [domain.post_style(artist, str(i)) for i in range(100)]
        self.assertTrue(any("400〜1200" in style for style in styles))
        self.assertTrue(any("掌編" in style for style in styles))
        news_actor = {**artist, "accountRole": "groupOfficial"}
        self.assertTrue(all("創作の脚色を加えない" in domain.post_style(news_actor, str(i)) for i in range(10)))

    def test_document_bytes_limit(self):
        with self.assertRaises(domain.Invalid):
            domain.document({"title": "資料", "content": "あ" * 50001})


class InfrastructureTests(unittest.TestCase):
    def test_auth_retention_and_no_idle_servers(self):
        resources = template()["Resources"]
        self.assertFalse(any(r["Type"] in ("AWS::EC2::Instance", "AWS::EC2::NatGateway", "AWS::RDS::DBInstance") for r in resources.values()))
        self.assertEqual(resources["Table"]["Properties"]["BillingMode"], "PAY_PER_REQUEST")
        self.assertEqual(resources["Table"]["DeletionPolicy"], "Retain")
        self.assertEqual(resources["Route"]["Properties"]["AuthorizationScopes"], ["secondbrain/admin"])
        for name, method in (("AppPersonaFollowGet", "GET"), ("AppPersonaFollowPut", "PUT")):
            route = resources[name]["Properties"]
            self.assertEqual(route["RouteKey"], method + " /v1/app/personas/{id}/follow")
            self.assertEqual(route["AuthorizationType"], "JWT")
            self.assertEqual(route["AuthorizationScopes"], ["secondbrain/app"])
        self.assertEqual(resources["Preflight"]["Properties"]["AuthorizationType"], "NONE")
        self.assertFalse(resources["Client"]["Properties"]["GenerateSecret"])
        self.assertEqual(resources["Client"]["Properties"]["AllowedOAuthFlows"], ["code"])
        self.assertEqual(resources["UserPool"]["Properties"]["MfaConfiguration"], "ON")
        self.assertNotIn("SecretString", resources["OpenAISecret"]["Properties"])
        self.assertNotIn("ReservedConcurrentExecutions", resources["Worker"]["Properties"])
        self.assertEqual(resources["WorkerAsync"]["Properties"]["MaximumRetryAttempts"], 0)
        api_policy = json.dumps(resources["ApiFunctionRole"])
        self.assertNotIn("secretsmanager:GetSecretValue", api_policy)

    def test_worker_cleanup_permission_is_limited_to_coordination_records(self):
        import fnmatch
        role = template()['Resources']['WorkerRole']
        statements = role['Properties']['Policies'][0]['PolicyDocument']['Statement']
        deletes = [s for s in statements if 'dynamodb:DeleteItem' in s.get('Action', [])]
        self.assertEqual(len(deletes), 1)
        grant = deletes[0]
        self.assertEqual(grant['Resource'], {'Fn::GetAtt': ['Table', 'Arn']})
        self.assertEqual(grant['Action'], ['dynamodb:DeleteItem'])
        patterns = grant['Condition']['ForAllValues:StringLike']['dynamodb:LeadingKeys']
        self.assertEqual(set(patterns), {'DOMAIN_REPORT_PENDING', 'DOMAIN_ACTIVE#*', 'DOMAIN_TOPIC_OWNER'})
        for key in ['DOMAIN_REPORT_PENDING', 'DOMAIN_ACTIVE#anime', 'DOMAIN_TOPIC_OWNER']:
            self.assertTrue(any(fnmatch.fnmatchcase(key, pattern) for pattern in patterns))
        for key in ['POSTS', 'DOCUMENTS', 'PERSONAS', 'SYSTEM', 'DOMAIN_TASKS#anime', 'DOMAIN_REPORTS', 'DOMAIN_REPORT_PENDING_OTHER']:
            self.assertFalse(any(fnmatch.fnmatchcase(key, pattern) for pattern in patterns))

    def test_persona_batch_sync_has_table_scoped_runtime_permission(self):
        resources = template()["Resources"]
        statements = resources["ApiFunctionRole"]["Properties"]["Policies"][0]["PolicyDocument"]["Statement"]
        grants = [s for s in statements if "dynamodb:BatchGetItem" in s["Action"]]
        self.assertEqual(len(grants), 1)
        self.assertEqual(grants[0]["Resource"], {"Fn::GetAtt": ["Table", "Arn"]})
        self.assertNotIn("dynamodb:BatchGetItem", json.dumps(resources["WorkerRole"]))


# AWS接続はMotoで遮断し、実際のSDK・DynamoDB式・トランザクションを検証する。
from moto import mock_aws
import boto3


@mock_aws
class BackendTests(unittest.TestCase):
    def setUp(self):
        image_reader = patch('news_images.article_image', return_value=None)
        image_reader.start()
        self.addCleanup(image_reader.stop)
        self.env = patch.dict(os.environ, {"AWS_DEFAULT_REGION": "ap-northeast-1", "AWS_ACCESS_KEY_ID": "testing", "AWS_SECRET_ACCESS_KEY": "testing", "TABLE_NAME": "test-table", "DOCUMENT_BUCKET": "test-documents", "ALLOWED_MODELS": "test-model"})
        self.env.start()
        table = boto3.resource("dynamodb").create_table(TableName="test-table", BillingMode="PAY_PER_REQUEST",
                    AttributeDefinitions=[{"AttributeName": k, "AttributeType": "S"} for k in ("pk", "sk")],
                    KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}])
        s3 = boto3.client("s3")
        s3.create_bucket(Bucket="test-documents", CreateBucketConfiguration={"LocationConstraint": "ap-northeast-1"})
        secret = boto3.client("secretsmanager").create_secret(Name="openai")
        os.environ["SECRET_ARN"] = secret["ARN"]
        service._services = None
        table.put_item(Item={"pk": "SYSTEM", "sk": "OWNER", "subject": "owner-sub"})
        self.table = table
        self.actor_id = str(uuid.uuid4())
        self.now = datetime(2026, 11, 19, 3, 0, tzinfo=timezone.utc)
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 11, 19, 3, 0, tzinfo=timezone.utc)
        self.clock = patch.object(service, "datetime", Clock)
        self.clock.start()

    def tearDown(self):
        self.clock.stop()
        self.env.stop()
        service._services = None

    def request(self, method, path, value=None, subject="owner-sub"):
        event = {"rawPath": path, "requestContext": {"http": {"method": method}, "authorizer": {"jwt": {"claims": {"sub": subject, "scope": "secondbrain/admin"}}}}}
        if value is not None:
            event["body"] = json.dumps(value)
        result = service.api(event, None)
        return result["statusCode"], json.loads(result["body"])

    def app_request(self, method, path, value=None, scope="secondbrain/app", after=None):
        event = {"rawPath": path, "requestContext": {"http": {"method": method}, "authorizer": {"jwt": {"claims": {"sub": "owner-sub", "scope": scope}}}}}
        if value is not None:
            event["body"] = json.dumps(value)
        if after is not None:
            event["queryStringParameters"] = {"after": after}
        result = service.api(event, None)
        return result["statusCode"], json.loads(result["body"])

    def test_operational_logs_owner_scope_and_private_s3_snapshot(self):
        self.table.put_item(Item={"pk":"JOBS", "sk":"one", "id":"one", "state":"failed", "errorCode":"ClientError", "body":"private"})
        for scope in ('secondbrain/app', 'secondbrain/notes'):
            self.assertEqual(self.app_request('GET', '/v1/operational-logs', scope=scope)[0], 403)
        self.assertEqual(self.request('GET', '/v1/operational-logs', subject='other-owner')[0], 403)
        with patch('costs.fetch') as fetch:
            status, value = self.request('PUT', '/v1/operational-logs', {})
            self.assertEqual(status, 200)
            self.assertEqual(value['failures'][0]['errorCode'], 'ClientError')
            self.assertNotIn('private', json.dumps(value))
            saved = json.loads(service.services()[1].get_object(Bucket='test-documents', Key='documents/operations/latest.json')['Body'].read())
            self.assertEqual(saved, value)
            fetch.assert_not_called()

    def test_blog_repeated_post_rests_then_creates_private_article(self):
        self.prepare()
        history = [{"id": str(uuid.uuid4()), "body": "過去の投稿" + str(i), "createdAt": self.now.isoformat()} for i in range(3)]
        self.table.put_item(Item={"pk": "PERSONA_HISTORY", "sk": self.actor_id, "items": history})
        self.assertEqual(self.tick(history[0]["body"])[0]["state"], "repeated")
        self.assertEqual(self.tick()[0]["state"], "resting")
        self.table.update_item(Key={"pk": "PERSONA_REST", "sk": self.actor_id}, UpdateExpression="SET #u = :zero", ExpressionAttributeNames={"#u": "until"}, ExpressionAttributeValues={":zero": 0})
        event = {"scheduledAt": (self.now + timedelta(minutes=5)).isoformat()}
        article = {"title": "まとめ", "html": "<p>本文</p>", "sourcePostIds": [p["id"] for p in history], "usage": {}}
        with patch.object(service.blog, "generate", return_value=article) as generate, patch.object(service.media, "generate", return_value=[b"\xff\xd8\xffheader"]) as image, patch.object(service, "call_openai") as post:
            self.assertEqual(service.worker(event, None)["state"], "article")
            self.assertEqual(service.worker(event, None)["state"], "resting")
            self.assertEqual(generate.call_count, 1)
            post.assert_not_called()
            image.assert_called_once()
            self.assertEqual(image.call_args.args[1], 1)
        saved = self.app_request("GET", "/v1/app/articles")[1]["items"][0]
        status, payload = self.app_request("GET", "/v1/app/post-images/" + saved["id"] + "/0")
        self.assertEqual(status, 200)
        self.assertEqual(payload["sha256"], saved["headerImage"]["sha256"])
        self.assertEqual(service.query("POSTS")[0], [])
        self.assertEqual(self.app_request("GET", "/v1/app/articles")[1]["items"][0]["title"], "まとめ")
        self.assertEqual(self.app_request("GET", "/v1/app/articles", scope="secondbrain/notes")[0], 403)
        self.assertEqual(self.app_request("PUT", "/v1/app/articles")[0], 403)

    def test_blog_requires_header_and_cleans_up_if_publication_cancelled(self):
        self.prepare()
        history = [{"id": str(uuid.uuid4()), "body": "材料" + str(i)} for i in range(3)]
        self.table.put_item(Item={"pk": "PERSONA_HISTORY", "sk": self.actor_id, "items": history})
        self.table.put_item(Item={"pk": "PERSONA_REST", "sk": self.actor_id, "until": 0, "articlePending": True})
        article = {"title": "記事", "html": "<article>本文</article>", "sourcePostIds": [p["id"] for p in history]}
        with patch.object(service.blog, "generate", return_value=article), patch.object(service.media, "generate", side_effect=ValueError("image failed")):
            self.assertEqual(self.tick()[0]["state"], "failed")
        self.assertEqual(service.query("ARTICLES")[0], [])
        self.assertTrue(service.get("PERSONA_REST", self.actor_id)["articlePending"])
        self.assertEqual(service.get("BLOG_IMAGE_BUDGET", "2026-11-19")["attempts"], 1)
        def cancel(*args):
            self.table.update_item(Key={"pk": "PERSONAS", "sk": self.actor_id}, UpdateExpression="SET enabled = :off", ExpressionAttributeValues={":off": False})
            return [b"\xff\xd8\xffheader"]
        with patch.object(service.blog, "generate", return_value=article), patch.object(service.media, "generate", side_effect=cancel):
            self.assertEqual(service.worker({"scheduledAt": (self.now + timedelta(minutes=5)).isoformat()}, None)["state"], "failed")
        self.assertEqual(service.query("ARTICLES")[0], [])
        self.assertEqual(service.query("POST_MEDIA")[0], [])
        self.assertEqual(service.services()[1].list_objects_v2(Bucket="test-documents").get("KeyCount"), 0)

    def daily_blog_fixture(self):
        self.prepare()
        history = [{"id": str(uuid.uuid4()), "body": "日次記事の材料" + str(i)} for i in range(3)]
        self.table.put_item(Item={"pk": "PERSONA_HISTORY", "sk": self.actor_id, "items": history})
        return {"title": "日次記事", "html": "<article>本文</article>", "sourcePostIds": [p["id"] for p in history]}

    def daily_blog_tick(self, when):
        with patch.object(service, "datetime") as clock:
            clock.now.return_value = when
            clock.fromisoformat.side_effect = datetime.fromisoformat
            return service.worker({"kind": "daily-blog", "scheduledAt": when.isoformat()}, None)

    def test_daily_blog_ignores_post_budget_rest_and_deduplicates_whole_day(self):
        import media
        article = self.daily_blog_fixture()
        self.table.put_item(Item={"pk": "DAILY", "sk": "2026-11-19", "attempts": 200})
        self.table.put_item(Item={"pk": "SYSTEM", "sk": "IMAGE_BUDGET", "revision": 1, "attempts": [int(self.now.timestamp())] * 4})
        self.table.put_item(Item={"pk": "PERSONA_REST", "sk": self.actor_id, "until": int(self.now.timestamp()) + 21600})
        with patch.object(service.blog, "generate", return_value=article) as text, patch.object(media, "generate", return_value=[b"\xff\xd8\xffheader"]) as image:
            self.assertEqual(self.daily_blog_tick(self.now)["state"], "article")
            self.assertEqual(self.daily_blog_tick(self.now)["state"], "article_already_published")
            self.assertEqual(self.daily_blog_tick(self.now + timedelta(hours=1))["state"], "article_already_published")
            self.assertEqual(text.call_count, 1)
            self.assertEqual(image.call_count, 1)
        daily = service.get("BLOG_DAILY", "2026-11-19")
        self.assertTrue(daily["published"])
        self.assertEqual(daily["attempts"], 1)
        self.assertEqual(service.get("BLOG_IMAGE_BUDGET", "2026-11-19")["attempts"], 1)
        self.assertEqual(len(service.get("SYSTEM", "IMAGE_BUDGET")["attempts"]), 4)
        self.assertEqual(service.get("DAILY", "2026-11-19")["attempts"], 200)
        self.assertEqual(len(service.query("ARTICLES")[0]), 1)
        with patch.object(service.blog, "generate", return_value=article), patch.object(media, "generate", return_value=[b"\xff\xd8\xffheader"]):
            self.assertEqual(self.daily_blog_tick(self.now + timedelta(days=1))["state"], "article")
        self.assertEqual(len(service.query("ARTICLES")[0]), 2)

    def test_daily_blog_failure_retries_next_hour_only_and_stops_at_three(self):
        import media
        article = self.daily_blog_fixture()
        with patch.object(service.blog, "generate", return_value=article) as text, patch.object(media, "generate", side_effect=ValueError("image failed")) as image:
            self.assertEqual(self.daily_blog_tick(self.now)["state"], "failed")
            self.assertEqual(self.daily_blog_tick(self.now)["state"], "duplicate_or_limit")
            self.assertEqual(self.daily_blog_tick(self.now + timedelta(hours=1))["state"], "failed")
            self.assertEqual(self.daily_blog_tick(self.now + timedelta(hours=2))["state"], "failed")
            self.assertEqual(self.daily_blog_tick(self.now + timedelta(hours=3))["state"], "article_daily_limit")
            self.assertEqual(text.call_count, 3)
            self.assertEqual(image.call_count, 3)
        self.assertEqual(service.get("BLOG_IMAGE_BUDGET", "2026-11-19")["attempts"], 3)
        self.assertIsNone(service.get("SYSTEM", "IMAGE_BUDGET"))
        self.assertEqual(service.query("ARTICLES")[0], [])

    def test_daily_blog_with_images_off_saves_body_without_image_calls_or_budget(self):
        article = self.daily_blog_fixture()
        self.table.update_item(Key={'pk':'PERSONAS', 'sk':self.actor_id}, UpdateExpression='SET generateImages = :off', ExpressionAttributeValues={':off':False})
        with patch.object(service.blog, 'generate', return_value=article) as text, patch.object(service.media, 'generate') as images:
            self.assertEqual(self.daily_blog_tick(self.now)['state'], 'article')
            self.assertEqual(self.daily_blog_tick(self.now + timedelta(hours=1))['state'], 'article_already_published')
            text.assert_called_once(); images.assert_not_called()
        saved = service.query('ARTICLES')[0][0]
        self.assertEqual(saved['imageState'], 'disabled')
        self.assertNotIn('headerImage', saved)
        self.assertNotIn('imageGeneration', saved)
        self.assertEqual(service.query('POST_MEDIA')[0], [])
        self.assertIsNone(service.get('BLOG_IMAGE_BUDGET', self.now.date().isoformat()))
        self.assertTrue(service.get('BLOG_DAILY', self.now.date().isoformat())['published'])

    def test_daily_blog_recovers_after_image_failure_and_normal_blog_counts_toward_day(self):
        import media
        article = self.daily_blog_fixture()
        with patch.object(service.blog, "generate", return_value=article), patch.object(media, "generate", side_effect=[ValueError("image failed"), [b"\xff\xd8\xffheader"]]):
            self.assertEqual(self.daily_blog_tick(self.now)["state"], "failed")
            self.assertEqual(self.daily_blog_tick(self.now + timedelta(hours=1))["state"], "article")
        self.assertEqual(service.get("BLOG_DAILY", "2026-11-19")["attempts"], 2)
        self.assertEqual(service.get("BLOG_IMAGE_BUDGET", "2026-11-19")["attempts"], 2)
        # 同日の類似投稿起点でも2記事目を生成しない。
        self.table.put_item(Item={"pk": "PERSONA_REST", "sk": self.actor_id, "until": 0, "articlePending": True})
        with patch.object(service.blog, "generate") as generate:
            self.assertEqual(self.tick()[0]["state"], "article_daily_limit")
            generate.assert_not_called()

    def test_daily_blog_respects_lease_disabled_and_jst_window(self):
        article = self.daily_blog_fixture()
        self.table.put_item(Item={"pk": "SYSTEM", "sk": "WORKER_LEASE", "leaseUntil": int(self.now.timestamp()) + 300})
        with patch.object(service.blog, "generate") as generate:
            self.assertEqual(self.daily_blog_tick(self.now)["state"], "duplicate_or_limit")
            self.assertIsNone(service.get("BLOG_DAILY", "2026-11-19"))
            self.assertEqual(self.daily_blog_tick(self.now.replace(hour=23))["state"], "not_due")
            self.table.update_item(Key={"pk": "SYSTEM", "sk": "SETTINGS"}, UpdateExpression="SET enabled = :off", ExpressionAttributeValues={":off": False})
            self.assertEqual(self.daily_blog_tick(self.now)["state"], "disabled")
            generate.assert_not_called()
        schedule = template()["Resources"]["BlogSchedule"]["Properties"]
        self.assertEqual(schedule["ScheduleExpressionTimezone"], "Asia/Tokyo")
        self.assertEqual(schedule["ScheduleExpression"], "cron(0 9-23 * * ? *)")
        self.assertEqual(json.loads(schedule["Target"]["Input"])["kind"], "daily-blog")

    def test_app_scope_cannot_access_keys_settings_or_admin_posts(self):
        for path in ("/v1/secret", "/v1/settings", "/v1/posts", "/v1/documents"):
            self.assertEqual(self.app_request("GET", path)[0], 403)
        self.assertEqual(self.app_request("GET", "/v1/app/personas")[0], 200)
        self.assertEqual(self.app_request("GET", "/v1/app/personas", scope="openid")[0], 403)

    def test_costs_only_explicit_refresh_and_scope_boundary(self):
        with patch.object(service.costs, 'fetch', return_value={'state': 'ok', 'amount': '1', 'scope': 'awsAccount'}) as fetch:
            self.assertEqual(self.request('GET', '/v1/costs')[1]['state'], 'notFetched')
            self.assertEqual(self.app_request('GET', '/v1/app/summary')[1]['costs']['state'], 'notFetched')
            fetch.assert_not_called()
            for scope in ('openid', 'secondbrain/notes', 'secondbrain/admin'):
                self.assertEqual(self.app_request('PUT', '/v1/app/costs/refresh', {}, scope=scope)[0], 403)
            event = {'rawPath': '/v1/app/costs/refresh', 'requestContext': {'http': {'method': 'PUT'}, 'authorizer': {'jwt': {'claims': {'sub': 'other-owner', 'scope': 'secondbrain/app'}}}}}
            self.assertEqual(service.api(event, None)['statusCode'], 403)
            fetch.assert_not_called()
            self.assertEqual(self.app_request('PUT', '/v1/app/costs/refresh', {})[0], 200)
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual(self.request('PUT', '/v1/costs/refresh', {})[0], 200)
            self.assertEqual(fetch.call_count, 1)
            self.table.update_item(Key={'pk': 'SYSTEM', 'sk': 'COST_SNAPSHOT'}, UpdateExpression='SET nextCheckEpoch = :zero', ExpressionAttributeValues={':zero': 0})
            self.request('GET', '/v1/costs')
            self.app_request('GET', '/v1/app/summary')
            self.assertEqual(fetch.call_count, 1)
            self.request('PUT', '/v1/costs/refresh', {})
            self.assertEqual(fetch.call_count, 2)
        resources = template()['Resources']
        self.assertEqual(resources['AppCostRefresh']['Properties']['AuthorizationScopes'], ['secondbrain/app'])

    def test_app_summary_empty_readonly_and_scope_boundary(self):
        status, summary = self.app_request("GET", "/v1/app/summary")
        self.assertEqual(status, 200)
        self.assertFalse(summary["enabled"])
        self.assertEqual((summary["attempts"], summary["posted"], summary["personaCount"], summary["documentCount"]), (0, 0, 0, 0))
        self.assertIsNone(summary["lastJob"])
        self.assertIsNone(summary["lastPostAt"])
        for scope in ("openid", "secondbrain/notes", "secondbrain/admin"):
            self.assertEqual(self.app_request("GET", "/v1/app/summary", scope=scope)[0], 403)
        self.assertEqual(self.app_request("PUT", "/v1/app/summary", {"enabled": True})[0], 403)
        event = {"rawPath": "/v1/app/summary", "requestContext": {"http": {"method": "GET"},
                 "authorizer": {"jwt": {"claims": {"sub": "other-owner", "scope": "secondbrain/app"}}}}}
        self.assertEqual(service.api(event, None)["statusCode"], 403)
        resources = template()["Resources"]
        self.assertEqual(resources["AppSummary"]["Properties"]["AuthorizationScopes"], ["secondbrain/app"])

    def test_app_summary_counts_latest_job_and_excludes_private_payloads(self):
        self.prepare()
        self.tick()
        self.table.put_item(Item={"pk": "DOCUMENTS", "sk": "doc", "content": "private-document",
                                 "objectKey": "private-key", "updatedAt": "2026-11-19T02:00:00Z"})
        self.table.put_item(Item={"pk": "JOBS", "sk": "zz-latest", "state": "failed", "createdAt": "later",
                                 "errorCode": "AI接続エラー HTTP 429", "privateDetail": "hidden-detail"})
        _, summary = self.app_request("GET", "/v1/app/summary")
        self.assertEqual((summary["attempts"], summary["posted"]), (1, 1))
        self.assertEqual((summary["personaCount"], summary["activePersonaCount"], summary["documentCount"]), (1, 1, 1))
        self.assertEqual(summary["lastDocumentUpdatedAt"], "2026-11-19T02:00:00Z")
        self.assertEqual(summary["lastJob"]["state"], "failed")
        self.assertTrue(summary["lastPostAt"])
        serialized = json.dumps(summary)
        for private in ("sk-test-secret", "private-document", "private-key", "hidden-detail", "archive", "body", "instructions"):
            self.assertNotIn(private, serialized)

    def test_group_upgrade_is_atomic_idempotent_and_preserves_uuid_and_settings(self):
        spec = json.loads((ROOT / 'src/persona_members.json').read_text())
        for name, identity in spec['groups'].items():
            archive = {'persona': {'id': identity, 'displayName': name, 'iconData': 'preserved'},
                       'configuration': {'role': '旧共用人物', 'instructions': '旧指示'}}
            self.assertEqual(self.request('PUT', '/v1/personas/' + identity,
                {'name': name, 'instructions': '旧指示', 'topics': '関心', 'enabled': True, 'revision': 0,
                 'archive': json.dumps(archive)})[0], 200)
        status, result = self.request('PUT', '/v1/setup/persona-groups', {})
        self.assertEqual((status, result['created'], result['personaCount']), (200, 9, 12))
        self.assertFalse(self.request('PUT', '/v1/setup/persona-groups', {})[1]['changed'])
        actors = service.catalog('PERSONAS')
        self.assertEqual(len(actors), 12)
        for identity in spec['groups'].values():
            group = service.get('PERSONAS', identity)
            self.assertEqual(group['accountRole'], 'groupOfficial')
            self.assertEqual(json.loads(group['archive'])['persona']['iconData'], 'preserved')
        member = spec['members'][0]['entry']['persona']
        self.assertEqual(service.get('PERSONAS', member['id'].lower())['name'], member['displayName'])
        self.assertEqual(self.app_request('PUT', '/v1/setup/persona-groups', {})[0], 403)

    def test_upgrade_missing_group_does_not_create_partial_members(self):
        self.assertEqual(self.request('PUT', '/v1/setup/persona-groups', {})[0], 400)
        self.assertEqual(service.catalog('PERSONAS'), [])
        self.assertIsNone(service.get('SYSTEM', 'PERSONA_GROUPS_V1'))

    def test_news_refresh_throttles_failures_and_never_uses_expired_or_used_news(self):
        self.request('PUT', '/v1/news/settings', {'enabled': True, 'revision': 0})
        article = {'id': '23411', 'sha256': 'hash', 'url': 'https://mrsgreenapple.com/news/detail/23411',
                   'title': '公式発表', 'excerpt': '確認済み情報', 'publishedAt': '2026-11-19'}
        with patch.object(service.news, 'collect', return_value=[article]) as fetch:
            self.assertEqual(service.refresh_news(self.now)['state'], 'ok')
            self.assertEqual(service.refresh_news(self.now)['state'], 'not_due')
            self.assertEqual(fetch.call_count, 1)
        actor = {'newsEntities': ['mrs-green-apple']}
        self.assertEqual(service.choose_news(actor, self.now)['id'], '23411')
        self.assertIsNone(service.choose_news({}, self.now))
        self.assertIsNone(service.choose_news(actor, self.now + timedelta(hours=9)))
        self.table.put_item(Item={'pk': 'NEWS_USED', 'sk': '23411#hash'})
        self.assertIsNone(service.choose_news(actor, self.now))
        with patch.object(service.news, 'collect', side_effect=ValueError('private-response')):
            self.assertEqual(service.refresh_news(self.now + timedelta(hours=6))['state'], 'failed')
        self.assertIsNone(service.choose_news(actor, self.now + timedelta(hours=6)))
        self.assertNotIn('private-response', json.dumps(service.news_status(), default=int))
        for path in ('/v1/news', '/v1/news/settings', '/v1/news/refresh'):
            self.assertEqual(self.app_request('GET', path)[0], 403)

    def test_news_post_saves_provenance_and_marks_used_only_on_success(self):
        self.prepare()
        self.table.update_item(Key={'pk': 'PERSONAS', 'sk': self.actor_id}, UpdateExpression='SET newsEntities = :n',
                               ExpressionAttributeValues={':n': ['mrs-green-apple']})
        self.request('PUT', '/v1/news/settings', {'enabled': True, 'revision': 0})
        item = {'id': '23411', 'sha256': 'hash', 'url': 'https://mrsgreenapple.com/news/detail/23411',
                'title': '公式発表', 'excerpt': '確認済み情報', 'publishedAt': '2026-11-19'}
        with patch.object(service.news, 'collect', return_value=[item]):
            service.refresh_news(self.now)
        result, call = self.tick()
        self.assertEqual(result['state'], 'posted')
        self.assertIn('公式ニュース', call.call_args.args[2])
        post = service.query('POSTS')[0][0]
        self.assertIn(item['url'], post['sources'][-1]['excerpt'])
        self.assertIsNotNone(service.get('NEWS_USED', '23411#hash'))
        self.assertEqual(service.get('DAILY', '2026-11-19')['attempts'], 1)

    def test_news_skip_does_not_consume_article_and_app_save_preserves_membership(self):
        self.prepare()
        self.table.update_item(Key={'pk': 'PERSONAS', 'sk': self.actor_id}, UpdateExpression='SET newsEntities = :n, accountRole = :role, groupId = :g',
                               ExpressionAttributeValues={':n': ['mrs-green-apple'], ':role': 'individual', ':g': 'group'})
        self.assertEqual(self.app_request('PUT', '/v1/app/personas/' + self.actor_id,
            {'name': '凪', 'instructions': '変更後', 'topics': '音楽', 'enabled': True, 'revision': 1})[0], 200)
        actor = service.get('PERSONAS', self.actor_id)
        self.assertEqual((actor['accountRole'], actor['groupId'], actor['newsEntities']), ('individual', 'group', ['mrs-green-apple']))
        self.request('PUT', '/v1/news/settings', {'enabled': True, 'revision': 0})
        item = {'id': '23411', 'sha256': 'hash', 'url': 'https://mrsgreenapple.com/news/detail/23411',
                'title': '公式発表', 'excerpt': '本文', 'publishedAt': '2026-11-19'}
        with patch.object(service.news, 'collect', return_value=[item]): service.refresh_news(self.now)
        result, _ = self.tick(generated='')
        self.assertEqual(result['state'], 'skipped')
        self.assertIsNone(service.get('NEWS_USED', '23411#hash'))

    def test_notes_scope_is_owner_only_and_cannot_reach_personas_or_keys(self):
        scope = "secondbrain/notes"
        self.assertEqual(self.app_request("GET", "/v1/notes/documents", scope=scope)[0], 200)
        for path in ("/v1/notes/personas", "/v1/notes/secret", "/v1/settings", "/v1/app/personas"):
            self.assertEqual(self.app_request("GET", path, scope=scope)[0], 403)
        self.assertEqual(self.app_request("GET", "/v1/notes/documents")[0], 403)
        identity = str(uuid.uuid4())
        value = {"title": "原本", "sourcePath": "foreign.md", "content": "本文", "revision": 0}
        self.assertEqual(self.request("PUT", "/v1/documents/" + identity, value)[0], 200)
        self.assertEqual(self.app_request("DELETE", "/v1/notes/documents/" + identity, {"revision": 1}, scope=scope)[0], 403)

    def test_forward_sync_pages_do_not_skip_posts_and_replay_is_stable(self):
        for number in range(55):
            self.table.put_item(Item={"pk": "POSTS", "sk": f"2026-{number:03}", "id": str(number)})
        status, first = self.app_request("GET", "/v1/app/posts")
        self.assertEqual(status, 200)
        self.assertEqual(len(first["items"]), 50)
        self.assertTrue(first["hasMore"])
        _, second = self.app_request("GET", "/v1/app/posts", after=first["after"])
        self.assertEqual([i["id"] for i in second["items"]], [str(n) for n in range(50, 55)])
        _, replay = self.app_request("GET", "/v1/app/posts", after=first["after"])
        self.assertEqual(second, replay)

    def test_machine_identity_cannot_change_other_documents_or_settings(self):
        os.environ["NOTES_ROLE_ARN"] = "arn:aws:iam::123456789012:role/notes"
        def request(path, value=None, arn="arn:aws:sts::123456789012:assumed-role/notes/mac"):
            event = {"rawPath": path, "body": json.dumps(value or {}), "requestContext": {"http": {"method": "PUT"}, "authorizer": {"iam": {"userArn": arn}}}}
            return service.api(event, None)["statusCode"]
        identity = str(uuid.uuid4())
        self.assertEqual(request("/v1/machine/settings"), 403)
        doc = {"sourcePath": "foreign.md", "title": "資料", "content": "本文", "revision": 0}
        self.assertEqual(request("/v1/machine/documents/" + identity, doc), 403)
        doc["sourcePath"] = "mac-notes/example.md"
        self.assertEqual(request("/v1/machine/documents/" + identity, doc, arn="arn:aws:sts::123456789012:assumed-role/other/mac"), 403)
        self.assertEqual(request("/v1/machine/documents/" + identity, doc), 200)

    def test_operations_summary_stops_and_rest_lease_are_readonly(self):
        config = {"enabled": False, "dailyLimit": 2}
        result = service.operation_summary(config, {"attempts": 2}, False)
        self.assertEqual(set(result["reasons"]), {"disabled", "missing_key", "no_persona", "daily_limit"})
        self.assertIsNone(result["lastSuccess"])
        self.assertIsNone(result["lastError"])
        self.assertEqual(result["historyCount"], 0)
        self.table.put_item(Item={"pk": "PERSONAS", "sk": self.actor_id, "id": self.actor_id, "name": "凪", "enabled": True})
        self.app_request("PUT", "/v1/app/personas/" + self.actor_id + "/follow", {"following": True})
        until = int(self.now.timestamp()) + 3600
        self.table.put_item(Item={"pk": "PERSONA_REST", "sk": self.actor_id, "until": until})
        self.table.put_item(Item={"pk": "SYSTEM", "sk": "WORKER_LEASE", "leaseUntil": until})
        result = service.operation_summary({"enabled": True, "dailyLimit": 200}, {}, True)
        self.assertEqual(result["reasons"], ["persona_rest"])
        self.assertTrue(result["running"])
        self.assertIsNotNone(result["restUntil"])
        self.assertIsNone(service.get("DAILY", "2026-11-19"))
        self.assertEqual(service.get("PERSONA_REST", self.actor_id)["until"], until)

    def test_operations_history_finds_errors_after_first_page_and_excludes_payloads(self):
        for n in range(105):
            self.table.put_item(Item={"pk": "JOBS", "sk": f"{n:04}", "createdAt": f"2026-11-19T{n // 60:02}:{n % 60:02}:00+00:00",
                                      "state": "failed" if n == 1 else "posted", "errorCode": "HTTPError", "body": "private"})
        self.table.put_item(Item={"pk": "POSTS", "sk": "2026-11-19T01:00", "createdAt": "2026-11-19T01:00:00+00:00",
                                  "personaName": "凪", "body": "private-post"})
        self.table.put_item(Item={"pk": "ARTICLES", "sk": "2026-11-19T02:00", "createdAt": "2026-11-19T02:00:00+00:00",
                                  "personaName": "凪", "html": "private-article"})
        result = service.operation_summary({"enabled": True, "dailyLimit": 200}, {}, True)
        self.assertEqual(result["historyCount"], 105)
        self.assertFalse(result["historyTruncated"])
        self.assertEqual(result["lastError"]["createdAt"], "2026-11-19T00:01:00+00:00")
        self.assertEqual(result["lastSuccess"]["kind"], "article")
        self.assertNotIn("private", json.dumps(result))

    def test_operations_quiet_hours_history_cap_and_opt_in(self):
        from datetime import datetime as RealDateTime
        class Night(RealDateTime):
            @classmethod
            def now(cls, tz=None):
                return RealDateTime(2026, 11, 19, 18, 0, tzinfo=timezone.utc)
        with patch.object(service, "datetime", Night):
            result = service.operation_summary({"enabled": True, "dailyLimit": 200}, {}, True)
        self.assertIn("quiet_hours", result["reasons"])
        page = [{"createdAt": "2026-11-19T03:00:00+00:00", "state": "skipped"}] * 100
        def fake_query(pk, **kwargs):
            return (page, {"pk": "JOBS", "sk": "next"}) if pk == "JOBS" else ([], None)
        with patch.object(service, "query", side_effect=fake_query) as q:
            result = service.operation_summary({"enabled": True, "dailyLimit": 200}, {}, True)
        self.assertEqual(result["historyCount"], 500)
        self.assertTrue(result["historyTruncated"])
        self.assertEqual(q.call_count, 9)
        self.request("PUT", "/v1/secret", {"key": "sk-test-secret"})
        self.assertNotIn("operations", self.request("GET", "/v1/status")[1])
        event = {"rawPath": "/v1/status", "queryStringParameters": {"operations": "1"},
                 "requestContext": {"http": {"method": "GET"}, "authorizer": {"jwt": {"claims": {"sub": "owner-sub", "scope": "secondbrain/admin"}}}}}
        response = service.api(event, None)
        self.assertEqual(response["statusCode"], 200)
        self.assertIn("operations", json.loads(response["body"]))

    def test_persona_display_text_survives_rename_app_update_and_conflict(self):
        value = {"name": "凪", "instructions": "静かに考える", "topics": "開発", "enabled": True,
                 "displayTitle": "相談相手", "introduction": "気軽に相談してください。", "revision": 0}
        path = "/v1/personas/" + self.actor_id
        self.assertEqual(self.request("PUT", path, value)[0], 200)
        value.update(name="新しい名前", revision=1)
        value.pop("displayTitle")
        value.pop("introduction")
        self.assertEqual(self.app_request("PUT", "/v1/app/personas/" + self.actor_id, value)[0], 200)
        item = self.request("GET", "/v1/personas")[1]["items"][0]
        self.assertEqual(item["name"], "新しい名前")
        self.assertEqual(item["displayTitle"], "相談相手")
        self.assertEqual(item["introduction"], "気軽に相談してください。")
        self.assertEqual(item["instructions"], "静かに考える")
        self.assertEqual(self.request("PUT", path, {**value, "displayTitle": "上書き"})[0], 409)
        self.assertEqual(service.get("PERSONAS", self.actor_id)["displayTitle"], "相談相手")

    def test_persona_display_text_rejects_invalid_values_without_writes(self):
        value = {"name": "凪", "instructions": "静か", "enabled": True, "revision": 0}
        for field, invalid in [("displayTitle", "あ" * 11), ("introduction", "あ" * 19),
                               ("displayTitle", ""), ("introduction", None),
                               ("displayTitle", "行\n区切り"), ("introduction", "制御\x00文字")]:
            self.assertEqual(self.request("PUT", "/v1/personas/" + self.actor_id,
                                          {**value, field: invalid})[0], 400)
            self.assertIsNone(service.get("PERSONAS", self.actor_id))

    def test_persona_display_update_preserves_archive_and_other_settings(self):
        archive = json.dumps({"persona": {"id": self.actor_id}, "configuration": {"role": "生成用の役割"}})
        value = {"name": "凪", "instructions": "静か", "enabled": True, "revision": 0, "archive": archive}
        path = "/v1/personas/" + self.actor_id
        self.assertEqual(self.request("PUT", path, value)[0], 200)
        self.table.update_item(Key={"pk": "PERSONAS", "sk": self.actor_id},
                               UpdateExpression="SET generateImages = :on, imageCount = :n",
                               ExpressionAttributeValues={":on": False, ":n": 2})
        value.pop("archive")
        value.update(revision=1, displayTitle="案内人", introduction="暮らしのヒントをお届け。")
        self.assertEqual(self.request("PUT", path, value)[0], 200)
        item = service.get("PERSONAS", self.actor_id)
        self.assertEqual(item["archive"], archive)
        self.assertFalse(item["generateImages"])
        self.assertEqual(item["imageCount"], 2)
        self.assertEqual(item["displayTitle"], "案内人")

    def test_admin_persona_cards_expose_only_display_metadata_from_archive(self):
        archive = {"persona": {"id": self.actor_id, "iconData": "aGVsbG8=", "iconMIMEType": "image/jpeg"},
                   "configuration": {"role": "編集者", "privateDetail": "非表示"}}
        self.table.put_item(Item={"pk": "PERSONAS", "sk": self.actor_id, "name": "凪",
                                 "archive": json.dumps(archive)})
        status, data = self.request("GET", "/v1/personas")
        self.assertEqual(status, 200)
        self.assertEqual(data["items"][0]["role"], "編集者")
        self.assertEqual(data["items"][0]["iconData"], "aGVsbG8=")
        self.assertNotIn("archive", data["items"][0])
        self.assertNotIn("privateDetail", json.dumps(data))
        self.assertNotIn("iconData", self.app_request("GET", "/v1/app/personas")[1]["items"][0])

    def test_persona_archive_uuid_and_optimistic_update(self):
        value = {"name": "凪", "instructions": "静か", "topics": "開発", "enabled": True, "revision": 0,
                 "archive": json.dumps({"persona": {"id": self.actor_id}, "configuration": {"enabledSkills": ["test"]}})}
        self.assertEqual(self.app_request("PUT", "/v1/app/personas/" + self.actor_id, value)[0], 200)
        self.assertEqual(self.app_request("PUT", "/v1/app/personas/" + self.actor_id, value)[0], 409)
        value.pop("archive")
        value["revision"] = 1
        self.assertEqual(self.request("PUT", "/v1/personas/" + self.actor_id, value)[0], 200)
        self.assertIn("archive", service.get("PERSONAS", self.actor_id))

    def prepare(self):
        self.assertEqual(self.request("PUT", "/v1/secret", {"key": "sk-test-secret"})[0], 200)
        self.assertEqual(self.request("PUT", "/v1/personas/" + self.actor_id, {"name": "凪", "instructions": "静かに考える", "topics": "Swift 開発", "enabled": True, "revision": 0})[0], 200)
        self.assertEqual(self.request("PUT", "/v1/settings", {"enabled": True, "dailyLimit": 200, "model": "test-model", "revision": 0})[0], 200)
        self.assertEqual(self.app_request("PUT", "/v1/app/personas/" + self.actor_id + "/follow", {"following": True})[0], 200)

    def test_admin_follow_uses_same_state_as_iphone(self):
        self.prepare()
        path = '/v1/personas/' + self.actor_id + '/follow'
        app = '/v1/app/personas/' + self.actor_id + '/follow'
        self.assertEqual(self.request('PUT', path, {'following': False}), (200, {'following': False}))
        self.assertEqual(self.app_request('GET', app), (200, {'following': False}))
        self.assertEqual(self.request('PUT', path, {'following': True}), (200, {'following': True}))
        self.assertEqual(self.app_request('GET', app), (200, {'following': True}))
        self.assertEqual(self.request('PUT', path, {'following': False}, subject='other')[0], 403)
        self.assertEqual(self.request('PUT', path, {'following': 'yes'})[0], 400)

    def test_follow_is_idempotent_and_unfollow_stops_all_automatic_generation(self):
        self.prepare()
        path = "/v1/app/personas/" + self.actor_id + "/follow"
        original = service.get("PERSONAS", self.actor_id)
        for _ in range(2):
            self.assertEqual(self.app_request("PUT", path, {"following": False}), (200, {"following": False}))
        for kind in (None, "daily-blog", "image-test"):
            with patch.object(service, "call_openai") as generate, patch.object(service.blog, "generate") as article, patch.object(service.media, "prepare") as image:
                result = service.worker({"scheduledAt": self.now.isoformat(), "kind": kind}, None)
                self.assertEqual(result["state"], "no_persona")
                generate.assert_not_called(); article.assert_not_called(); image.assert_not_called()
        status = service.get("SYSTEM", "FOLLOW_ACTIVITY")
        self.assertEqual(status["state"], "no_followed_persona")
        self.assertEqual(status["eligiblePersonaIds"], [])
        self.assertEqual(service.get("PERSONAS", self.actor_id), original)
        self.assertEqual(self.app_request("GET", path), (200, {"following": False}))
        self.assertEqual(self.app_request("PUT", path, {"following": "yes"})[0], 400)
        self.assertEqual(self.app_request("PUT", path, {"following": True, "enabled": True})[0], 400)
        self.assertEqual(self.app_request("GET", path, scope="openid")[0], 403)
        self.assertEqual(self.app_request("PUT", path, {"following": True})[0], 200)
        self.assertEqual(self.tick()[0]["state"], "posted")

    def test_missing_follow_defaults_to_paused_and_unfollow_during_generation_cancels_save(self):
        self.prepare()
        self.table.delete_item(Key={"pk": "PERSONA_FOLLOWS", "sk": self.actor_id})
        self.assertEqual(self.tick()[0]["state"], "no_persona")
        path = "/v1/app/personas/" + self.actor_id + "/follow"
        self.app_request("PUT", path, {"following": True})
        def generate(*args):
            self.app_request("PUT", path, {"following": False})
            return "生成中にフォローを解除した投稿", {}
        with patch.object(service, "call_openai", side_effect=generate):
            self.assertEqual(service.worker({"scheduledAt": self.now.isoformat()}, None)["state"], "failed")
        self.assertEqual(service.query("POSTS")[0], [])

    def tick(self, generated="開発の続きを考えてみよう。"):
        with patch.object(service, "call_openai", return_value=(generated, {"input_tokens": 120, "output_tokens": 30})) as call:
            result = service.worker({"scheduledAt": self.now.isoformat()}, None)
        return result, call

    def test_explicit_one_image_test_uses_same_worker_budget_and_never_calls_text_generation(self):
        import media
        self.prepare_artist(4)
        event = {"kind":"image-test", "requestId":str(uuid.uuid4()), "personaId":self.actor_id, "scheduledAt":self.now.isoformat()}
        with patch.object(service, 'call_openai') as text, patch.object(media, 'generate', return_value=media.ImageBatch([b'\xff\xd8\xffimage'], {'input_tokens':20, 'output_tokens':823})) as images:
            self.assertEqual(service.worker(event, None)['state'], 'posted')
            self.assertEqual(service.worker(event, None)['state'], 'duplicate_or_limit')
            text.assert_not_called()
            self.assertEqual(images.call_count, 1)
            self.assertEqual(images.call_args.args[1], 1)
        post = service.query('POSTS')[0][0]
        self.assertTrue(post['testRun'])
        self.assertEqual(post['imageUsage']['output_tokens'], 823)
        self.assertEqual(post['imageGeneration']['model'], 'gpt-image-2.6-flare')
        self.assertEqual(post['imageGeneration']['usage']['output_tokens'], 823)
        self.assertEqual(post['imageGeneration']['count'], 1)
        self.assertEqual(len(service.get('SYSTEM', 'IMAGE_BUDGET')['attempts']), 1)

    def prepare_artist(self, count=1):
        self.prepare()
        self.assertEqual(self.request("PUT", "/v1/personas/" + self.actor_id, {"name": "空のアトリエ", "instructions": "役割: 写真家。風景の創作", "topics": "景色", "enabled": True, "revision": 1})[0], 200)
        self.assertEqual(self.app_request("PUT", "/v1/app/personas/" + self.actor_id + "/images", {"revision": 2, "generateImages": True, "imageCount": count})[0], 200)

    def test_cloud_creative_images_publish_without_any_app_sync_and_replay_is_free(self):
        import media
        self.prepare_artist(2)
        jpeg = b'\xff\xd8\xffimage'
        with patch.object(media, 'generate', return_value=[jpeg, jpeg]) as images:
            result, _ = self.tick()
            self.assertEqual(result['state'], 'posted')
            self.assertEqual(images.call_args.args[1], 2)
            self.assertEqual(self.tick()[0]['state'], 'duplicate_or_limit')
            self.assertEqual(images.call_count, 1)
        post = service.query('POSTS')[0][0]
        self.assertEqual(post['imageState'], 'ready')
        self.assertEqual(len(post['images']), 2)
        self.assertEqual(len(service.get('SYSTEM', 'IMAGE_BUDGET')['attempts']), 2)
        # 正規app APIで保存済み画像を取得。GETは画像を生成しない。
        status, payload = self.app_request('GET', '/v1/app/post-images/' + post['id'] + '/0')
        self.assertEqual(status, 200)
        import base64
        self.assertEqual(base64.b64decode(payload['jpeg']), jpeg)
        self.assertEqual(payload['sha256'], post['images'][0]['sha256'])
        self.assertEqual(self.app_request('GET', '/v1/app/post-images/' + post['id'] + '/4')[0], 400)
        self.assertEqual(self.app_request('GET', '/v1/app/post-images/' + post['id'] + '/0', scope='secondbrain/notes')[0], 403)
        self.assertEqual(self.app_request('PUT', '/v1/app/post-images/' + post['id'] + '/0')[0], 403)
        service.services()[1].put_object(Bucket='test-documents', Key=f"media/{post['id']}/0.jpg", Body=b'tampered')
        self.assertEqual(self.app_request('GET', '/v1/app/post-images/' + post['id'] + '/0')[0], 400)

    def test_cloud_image_failure_keeps_text_and_consumes_budget(self):
        import media
        self.prepare_artist()
        with patch.object(media, 'generate', side_effect=TimeoutError):
            self.assertEqual(self.tick()[0]['state'], 'posted')
        post = service.query('POSTS')[0][0]
        self.assertEqual(post['imageState'], 'failed')
        self.assertEqual(post['images'], [])
        self.assertEqual(len(service.get('SYSTEM', 'IMAGE_BUDGET')['attempts']), 1)

    def test_cloud_images_rolling_budget_and_news_exclusion(self):
        import media
        for _ in range(25):
            self.assertEqual(media.reserve(self.table, self.now, 1), 1)
        self.assertEqual(media.reserve(self.table, self.now, 4), 0)
        self.assertEqual(media.reserve(self.table, self.now - timedelta(hours=1), 1), 0)
        self.assertEqual(media.reserve(self.table, self.now + timedelta(hours=24), 4), 4)
        self.assertFalse(media.eligible({'name': 'ニュース写真', 'instructions': '写真家'}))
        self.assertFalse(media.eligible({'name': '画家', 'instructions': '創作', 'accountRole': 'groupOfficial'}))
        self.assertFalse(media.eligible({'name': '画家', 'instructions': '創作', 'generateImages': False}))

    def test_cloud_image_limit_twenty_five_clamps_final_batch(self):
        import media
        for _ in range(6):
            self.assertEqual(media.reserve(self.table, self.now, 4), 4)
        self.assertEqual(media.reserve(self.table, self.now, 4), 1)
        self.assertEqual(media.reserve(self.table, self.now, 1), 0)
        self.assertEqual(len(service.get('SYSTEM', 'IMAGE_BUDGET')['attempts']), 25)
        # 通常画像枠を使い切ってもブログは従来の専用枠を使う。
        self.assertEqual(media.reserve(self.table, self.now, 1, article_header=True), 1)

    def test_cloud_images_cleanup_if_persona_stops_before_publication(self):
        import media
        self.prepare_artist()
        def stop(*args):
            self.table.update_item(Key={'pk':'PERSONAS', 'sk':self.actor_id}, UpdateExpression='SET enabled = :off', ExpressionAttributeValues={':off':False})
            return [b'\xff\xd8\xffimage']
        with patch.object(media, 'generate', side_effect=stop):
            self.assertEqual(self.tick()[0]['state'], 'failed')
        self.assertEqual(service.query('POSTS')[0], [])
        self.assertEqual(service.services()[1].list_objects_v2(Bucket='test-documents', Prefix='media/')['KeyCount'], 0)

    def test_document_provenance_uses_authenticated_channel_and_preserves_creator(self):
        identity = str(uuid.uuid4())
        value = {"title": "資料", "sourcePath": "mac-notes/test.md", "content": "初版", "revision": 0,
                 "createdBy": "forged", "createdVia": "machine_sync", "updatedBy": "forged"}
        status, created = self.request("PUT", "/v1/documents/" + identity, value)
        self.assertEqual(status, 200)
        self.assertEqual(created["createdBy"], "owner")
        self.assertEqual(created["createdVia"], "admin")
        self.assertEqual(created["updatedBy"], "owner")
        self.assertEqual(created["createdAt"], created["updatedAt"])
        status, updated = self.app_request("PUT", "/v1/notes/documents/" + identity,
             {**value, "revision": 1, "content": "更新版"}, scope="secondbrain/notes")
        self.assertEqual(status, 200)
        self.assertEqual(updated["createdBy"], "owner")
        self.assertEqual(updated["createdVia"], "admin")
        self.assertEqual(updated["createdAt"], created["createdAt"])
        self.assertEqual(updated["updatedVia"], "notes_sync")
        self.assertEqual(updated["updatedBy"], "owner")
        self.assertEqual(self.request("PUT", "/v1/documents/" + identity, {**value, "revision": 1})[0], 409)
        self.assertEqual(service.get("DOCUMENTS", identity)["updatedVia"], "notes_sync")

    def test_document_provenance_legacy_creator_stays_unknown_and_machine_is_distinct(self):
        identity = str(uuid.uuid4())
        value = {"title": "旧資料", "sourcePath": "old.md", "content": "本文", "revision": 0}
        self.assertEqual(self.request("PUT", "/v1/documents/" + identity, value)[0], 200)
        self.table.update_item(Key={"pk": "DOCUMENTS", "sk": identity},
            UpdateExpression="REMOVE createdAt, createdBy, createdVia, updatedBy, updatedVia")
        status, updated = self.request("PUT", "/v1/documents/" + identity, {**value, "revision": 1})
        self.assertEqual(status, 200)
        self.assertNotIn("createdAt", updated)
        self.assertNotIn("createdBy", updated)
        self.assertEqual(updated["updatedBy"], "owner")
        provenance = service.document_provenance({"rawPath": "/v1/machine/documents/" + identity}, None)
        self.assertEqual(provenance["createdBy"], "sync_service")
        self.assertEqual(provenance["updatedVia"], "machine_sync")

    def test_admin_post_images_reuses_integrity_checks_and_rejects_other_scopes(self):
        import hashlib
        jpeg = b"\xff\xd8\xffadmin-image"
        post_id = str(uuid.uuid4())
        key = f"media/{post_id}/0.jpg"
        digest = hashlib.sha256(jpeg).hexdigest()
        self.table.put_item(Item={"pk": "POST_MEDIA", "sk": post_id, "images": [{"key": key, "sha256": digest}]})
        service.services()[1].put_object(Bucket="test-documents", Key=key, Body=jpeg)
        path = "/v1/post-images/" + post_id + "/0"
        with patch.object(service.media, "generate") as generate:
            status, value = self.request("GET", path)
            generate.assert_not_called()
        self.assertEqual(status, 200)
        self.assertEqual(value["sha256"], digest)
        self.assertEqual(self.app_request("GET", "/v1/app/post-images/" + post_id + "/0")[1], value)
        self.assertEqual(self.request("GET", path, subject="another-owner")[0], 403)
        self.assertEqual(self.app_request("GET", path)[0], 403)
        self.assertEqual(self.app_request("GET", path, scope="secondbrain/notes")[0], 403)
        self.assertEqual(self.request("PUT", path)[0], 400)
        self.assertEqual(self.request("GET", "/v1/post-images/" + post_id + "/4")[0], 400)
        self.assertEqual(self.request("GET", "/v1/post-images/" + str(uuid.uuid4()) + "/0")[0], 400)
        service.services()[1].put_object(Bucket="test-documents", Key=key, Body=b"tampered")
        self.assertEqual(self.request("GET", path)[0], 400)
        self.assertEqual(service.query("POST_VIEWS")[0], [])
        self.assertEqual(service.query("POSTS")[0], [])

    def test_admin_image_settings_roundtrip_app_compatibility_and_conflict(self):
        self.prepare_artist(4)
        before = service.get("PERSONAS", self.actor_id)
        value = {"revision": 3, "name": before["name"], "instructions": before["instructions"],
                 "topics": before["topics"], "enabled": before["enabled"], "generateImages": False, "imageCount": 2}
        path = "/v1/personas/" + self.actor_id
        with patch.object(service.media, "generate") as generate:
            self.assertEqual(self.request("PUT", path, value)[0], 200)
            generate.assert_not_called()
        item = self.request("GET", "/v1/personas")[1]["items"][0]
        self.assertFalse(item["generateImages"])
        self.assertEqual(item["imageCount"], 2)
        self.assertEqual(item["instructions"], before["instructions"])
        self.assertEqual(self.request("PUT", path, {**value, "generateImages": True})[0], 409)
        self.assertEqual(self.app_request("PUT", "/v1/app/personas/" + self.actor_id + "/images",
                                         {"revision": 4, "generateImages": True, "imageCount": 3})[0], 200)
        omitted = {k: v for k, v in value.items() if k not in ("generateImages", "imageCount")}
        omitted["revision"] = 5
        self.assertEqual(self.request("PUT", path, omitted)[0], 200)
        item = service.get("PERSONAS", self.actor_id)
        self.assertTrue(item["generateImages"])
        self.assertEqual(item["imageCount"], 3)
        self.assertEqual(service.query("POSTS")[0], [])

    def test_admin_image_settings_rejects_invalid_pair_and_scope_without_mutation(self):
        self.prepare_artist(1)
        before = service.get("PERSONAS", self.actor_id)
        value = {"revision": 3, "name": before["name"], "instructions": before["instructions"],
                 "topics": before["topics"], "enabled": before["enabled"]}
        path = "/v1/personas/" + self.actor_id
        for invalid in [{"generateImages": True}, {"imageCount": 2}, {"generateImages": "yes", "imageCount": 1},
                        {"generateImages": True, "imageCount": True}, {"generateImages": False, "imageCount": 0},
                        {"generateImages": True, "imageCount": 5}, {"generateImages": True, "imageCount": 1.5}]:
            self.assertEqual(self.request("PUT", path, {**value, **invalid})[0], 400)
            self.assertEqual(service.get("PERSONAS", self.actor_id), before)
        self.assertEqual(self.request("PUT", path, {**value, "generateImages": False, "imageCount": 2},
                                      subject="another-owner")[0], 403)
        self.assertEqual(service.get("PERSONAS", self.actor_id), before)

    def test_cloud_image_settings_validate_revision_and_survive_normal_persona_edits(self):
        self.prepare_artist(4)
        self.assertEqual(self.app_request('PUT', '/v1/app/personas/' + self.actor_id + '/images', {'revision':3, 'generateImages':True, 'imageCount':5})[0], 400)
        self.assertEqual(self.app_request('PUT', '/v1/app/personas/' + self.actor_id + '/images', {'revision':1, 'generateImages':True, 'imageCount':1})[0], 409)
        self.assertEqual(self.request('PUT', '/v1/personas/' + self.actor_id, {'revision':3, 'name':'画家', 'instructions':'風景', 'topics':'色', 'enabled':True})[0], 200)
        self.assertEqual(service.get('PERSONAS', self.actor_id)['imageCount'], 4)

    def test_owner_only_and_missing_owner_fail_closed(self):
        self.assertEqual(self.request("GET", "/v1/status", subject="another-user")[0], 403)
        self.table.delete_item(Key={"pk": "SYSTEM", "sk": "OWNER"})
        self.assertEqual(self.request("GET", "/v1/status")[0], 403)

    def test_key_is_write_only_and_initially_stopped(self):
        status = self.request("GET", "/v1/status")[1]
        self.assertFalse(status["settings"]["enabled"])
        self.assertFalse(status["keyConfigured"])
        self.request("PUT", "/v1/secret", {"key": "sk-test-secret"})
        status = self.request("GET", "/v1/status")[1]
        self.assertTrue(status["keyConfigured"])
        for path in ["/v1/status", "/v1/audit", "/v1/secret"]:
            self.assertNotIn("sk-test-secret", json.dumps(self.request("GET", path)))

    def test_settings_require_key_persona_and_allowlisted_model(self):
        config = {"enabled": True, "dailyLimit": 200, "model": "test-model", "revision": 0}
        self.assertEqual(self.request("PUT", "/v1/settings", config)[0], 400)
        self.request("PUT", "/v1/secret", {"key": "sk-test-secret"})
        self.assertEqual(self.request("PUT", "/v1/settings", config)[0], 400)
        self.assertEqual(self.request("PUT", "/v1/settings", {**config, "model": "unapproved"})[0], 400)

    def test_settings_daily_limit_300_roundtrip_and_301_rejected(self):
        self.prepare()
        current = self.request("GET", "/v1/status")[1]["settings"]
        code, saved = self.request("PUT", "/v1/settings", {**current, "dailyLimit": 300})
        self.assertEqual(code, 200)
        self.assertEqual(saved["dailyLimit"], 300)
        self.assertEqual(self.request("PUT", "/v1/settings", {**saved, "dailyLimit": 301})[0], 400)
        self.assertEqual(self.request("GET", "/v1/status")[1]["settings"]["dailyLimit"], 300)

    def test_stale_settings_revision_does_not_overwrite(self):
        self.prepare()
        stale = {"enabled": False, "dailyLimit": 20, "model": "test-model", "revision": 0}
        self.assertEqual(self.request("PUT", "/v1/settings", stale)[0], 409)
        self.assertEqual(self.request("GET", "/v1/status")[1]["settings"]["dailyLimit"], 200)

    def test_post_is_atomic_and_duplicate_tick_does_not_call_ai(self):
        self.prepare()
        result, call = self.tick()
        self.assertEqual(result["state"], "posted")
        self.assertEqual(call.call_count, 1)
        self.assertEqual(len(self.request("GET", "/v1/posts")[1]["items"]), 1)
        result, call = self.tick()
        self.assertEqual(result["state"], "duplicate_or_limit")
        self.assertEqual(call.call_count, 0)
        status = self.request("GET", "/v1/status")[1]
        self.assertEqual(status["today"]["attempts"], 1)
        self.assertEqual(status["today"]["posted"], 1)

    def test_ai_scan_counts_before_failed_generation_and_duplicate_does_not_recount(self):
        self.prepare()
        identity = str(uuid.uuid4())
        self.table.put_item(Item={"pk": "POSTS", "sk": "2026-11-18#previous", "id": identity, "body": "以前の投稿"})
        with patch.object(service, "call_openai", side_effect=RuntimeError("offline")):
            self.assertEqual(service.worker({"scheduledAt": self.now.isoformat()}, None)["state"], "failed")
        self.assertEqual(service.get("POST_VIEWS", identity)["aiReference"], 1)
        self.tick()
        self.assertEqual(service.get("POST_VIEWS", identity)["aiReference"], 1)
        result = service.app_route("GET", "/v1/app/post-views", {"queryStringParameters": {"ids": identity + "," + identity}})
        self.assertEqual(result["items"], [{"id": identity, "aiReference": 1}])
        with self.assertRaises(domain.Invalid):
            service.app_route("GET", "/v1/app/post-views", {"queryStringParameters": {"ids": "bad"}})
        self.assertEqual(self.app_request("PUT", "/v1/app/post-views")[0], 403)
        self.assertEqual(self.app_request("GET", "/v1/app/post-views", scope="secondbrain/notes")[0], 403)

    def test_persona_history_is_saved_atomically_and_repeats_are_skipped(self):
        self.prepare()
        old = "知らない仕組みは、まず入力・処理・出力の3つに分けて見てみよう。身近な道具を選ぶのが入口です。"
        result, _ = self.tick(old)
        self.assertEqual(result["state"], "posted")
        history = service.get("PERSONA_HISTORY", self.actor_id)["items"]
        self.assertEqual(history[0]["body"], old)
        self.now += timedelta(minutes=10)
        result, call = self.tick(old.replace("道具", "機器"))
        self.assertEqual(result["state"], "repeated")
        self.assertEqual(service.get("DAILY", "2026-11-19")["posted"], 1)
        self.assertEqual(len(service.query("POSTS")[0]), 1)
        self.assertEqual(service.get("PERSONA_HISTORY", self.actor_id)["items"], history)
        prompt = json.loads(call.call_args.args[2])
        self.assertEqual(prompt["personaRecentPosts"][0]["body"], old)

    def test_daily_limit_never_calls_ai_when_consumed(self):
        self.prepare()
        self.table.put_item(Item={"pk": "DAILY", "sk": "2026-11-19", "attempts": 200})
        result, call = self.tick()
        self.assertEqual(result["state"], "duplicate_or_limit")
        self.assertFalse(call.called)

    def test_stopped_and_stale_events_do_not_call_ai(self):
        result, call = self.tick()
        self.assertEqual(result["state"], "disabled")
        self.assertFalse(call.called)
        self.prepare()
        result = service.worker({"scheduledAt": (self.now - timedelta(hours=1)).isoformat()}, None)
        self.assertEqual(result["state"], "stale")

    def test_stop_during_generation_cancels_save(self):
        self.prepare()
        def stop(*args):
            self.request("PUT", "/v1/settings", {"enabled": False, "dailyLimit": 200, "model": "test-model", "revision": 1})
            return "これは保存しない。", {}
        with patch.object(service, "call_openai", side_effect=stop):
            result = service.worker({"scheduledAt": self.now.isoformat()}, None)
        self.assertEqual(result["state"], "cancelled")
        self.assertEqual(self.request("GET", "/v1/posts")[1]["items"], [])

    def test_source_settings_roundtrip_legacy_preservation_conflict_and_scope(self):
        self.prepare()
        identity = str(uuid.uuid4())
        self.request("PUT", "/v1/documents/" + identity, {"title": "Swift", "content": "private-document", "revision": 0})
        code, listing = self.app_request("GET", "/v1/app/documents")
        self.assertEqual(code, 200)
        self.assertNotIn("private-document", json.dumps(listing))
        self.assertNotIn("objectKey", json.dumps(listing))
        settings = {"revision": 1, "documentIds": [identity], "externalSearchEnabled": True,
                    "externalSearchTopics": "Swift official releases", "externalSearchDomains": ["swift.org"],
                    "imageSelectionPolicy": "charts", "imageSelectionInstructions": "グラフだけ。広告は除外"}
        path = "/v1/app/personas/" + self.actor_id + "/sources"
        code, saved = self.app_request("PUT", path, {**settings, "name": "must not change"})
        self.assertEqual(code, 200)
        self.assertEqual(saved["name"], "凪")
        self.assertEqual(saved["documentIds"], [identity])
        self.assertEqual(saved["externalSearchDomains"], ["swift.org"])
        self.assertEqual(self.app_request("PUT", path, settings)[0], 409)
        self.assertEqual(self.app_request("PUT", path, settings, scope="secondbrain/notes")[0], 403)
        code, updated = self.app_request("PUT", "/v1/app/personas/" + self.actor_id,
            {"name": "凪", "instructions": "変更", "topics": "Swift", "enabled": True, "revision": 2})
        self.assertEqual(code, 200)
        self.assertEqual(updated["documentIds"], [identity])
        self.assertTrue(updated["externalSearchEnabled"])
        self.assertEqual(updated["imageSelectionInstructions"], "グラフだけ。広告は除外")
        code, cleared = self.app_request("PUT", path, {"revision": 3, "documentIds": [], "externalSearchEnabled": False})
        self.assertEqual(code, 200)
        self.assertEqual(cleared["documentIds"], [])
        self.assertFalse(cleared["externalSearchEnabled"])
        self.assertEqual(self.app_request("PUT", path, {"revision": 4, "documentIds": [str(uuid.uuid4())]})[0], 400)

    def test_worker_excludes_unselected_documents_and_preserves_web_sources(self):
        self.prepare()
        identity = str(uuid.uuid4())
        self.request("PUT", "/v1/documents/" + identity, {"title": "Swift", "content": "private-unselected", "revision": 0})
        ref = {"id": "web-test", "sha256": "hash", "title": "外部検索", "excerpt": "https://swift.org/news/ 公開情報"}
        with patch.object(service, "search_specialty", return_value=([ref], {"total_tokens": 10})), patch.object(service, "call_openai", return_value=("新しい情報です。", {})) as call:
            self.assertEqual(service.worker({"scheduledAt": self.now.isoformat()}, None)["state"], "posted")
        self.assertNotIn("private-unselected", call.call_args[0][2])
        post = self.request("GET", "/v1/posts")[1]["items"][0]
        self.assertEqual(post["sources"], [ref])
        self.assertEqual(post["usage"]["externalSearch"]["total_tokens"], 10)

    def test_search_failure_does_not_post_or_retry(self):
        self.prepare()
        with patch.object(service, "search_specialty", side_effect=domain.Invalid("外部検索失敗")), patch.object(service, "call_openai") as call:
            self.assertEqual(service.worker({"scheduledAt": self.now.isoformat()}, None)["state"], "failed")
            self.assertFalse(call.called)
        self.assertEqual(self.tick()[0]["state"], "duplicate_or_limit")
        self.assertEqual(self.request("GET", "/v1/posts")[1]["items"], [])

    def test_document_ingestion_prompt_provenance_and_removal(self):
        self.prepare()
        identity = str(uuid.uuid4())
        value = {"title": "Swift開発", "sourcePath": "project/design.md", "content": "これは未実装の提案です。", "revision": 0}
        code, doc = self.request("PUT", "/v1/documents/" + identity, value)
        self.assertEqual(code, 200)
        self.assertNotIn("objectKey", doc)
        self.app_request("PUT", "/v1/app/personas/" + self.actor_id + "/sources", {"revision": 1, "documentIds": [identity]})
        result, call = self.tick()
        self.assertEqual(result["state"], "posted")
        self.assertIn("未実装", call.call_args[0][2])
        post = self.request("GET", "/v1/posts")[1]["items"][0]
        self.assertEqual(post["sources"][0]["sha256"], doc["sha256"])
        self.assertEqual(self.request("PUT", "/v1/documents/" + identity, value)[0], 409)
        self.assertEqual(self.request("DELETE", "/v1/documents/" + identity, {"revision": 1})[0], 200)
        self.assertEqual(self.request("GET", "/v1/documents")[1]["items"], [])
        self.assertEqual(self.request("GET", "/v1/posts")[1]["items"][0]["sources"][0]["excerpt"], value["content"])

    def test_failure_and_skip_consume_attempt_without_automatic_retry(self):
        self.prepare()
        with patch.object(service, "call_openai", side_effect=domain.Invalid("AI接続エラー HTTP 429")):
            self.assertEqual(service.worker({"scheduledAt": self.now.isoformat()}, None)["state"], "failed")
        self.assertEqual(self.request("GET", "/v1/status")[1]["today"]["attempts"], 1)
        self.assertEqual(self.tick()[0]["state"], "duplicate_or_limit")

    def test_document_limit_is_atomic_and_update_does_not_consume_slot(self):
        self.table.put_item(Item={"pk": "SYSTEM", "sk": "DOCUMENT_COUNT", "documentCount": domain.MAX_DOCUMENTS - 1})
        identity = str(uuid.uuid4())
        value = {"title": "資料", "content": "本文", "revision": 0}
        self.assertEqual(self.request("PUT", "/v1/documents/" + identity, value)[0], 200)
        self.assertEqual(self.request("PUT", "/v1/documents/" + str(uuid.uuid4()), value)[0], 409)
        self.assertEqual(self.request("PUT", "/v1/documents/" + identity, {**value, "revision": 1})[0], 200)
        self.assertEqual(service.get("SYSTEM", "DOCUMENT_COUNT")["documentCount"], domain.MAX_DOCUMENTS)

    def test_reference_removed_during_generation_cannot_create_post(self):
        self.prepare()
        identity = str(uuid.uuid4())
        self.request("PUT", "/v1/documents/" + identity, {"title": "Swift", "content": "参照対象", "revision": 0})
        self.app_request("PUT", "/v1/app/personas/" + self.actor_id + "/sources", {"revision": 1, "documentIds": [identity]})
        def remove(*args):
            self.request("DELETE", "/v1/documents/" + identity, {"revision": 1})
            return "これは保存しない。", {}
        with patch.object(service, "call_openai", side_effect=remove):
            result = service.worker({"scheduledAt": self.now.isoformat()}, None)
        self.assertEqual(result["state"], "failed")
        self.assertEqual(self.request("GET", "/v1/posts")[1]["items"], [])

    def test_persona_limit_uses_atomic_counter(self):
        self.table.put_item(Item={"pk": "SYSTEM", "sk": "PERSONA_COUNT", "personaCount": domain.MAX_PERSONAS})
        code, _ = self.request("PUT", "/v1/personas/" + str(uuid.uuid4()), {"name": "凪", "instructions": "静かな口調", "topics": "", "enabled": True, "revision": 0})
        self.assertEqual(code, 409)
        self.assertEqual(service.catalog("PERSONAS"), [])

    def test_transport_uses_official_endpoint_and_does_not_store_response(self):
        self.prepare()
        payload = {"status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": '{"body":"静かな朝。"}'}]}], "usage": {"input_tokens": 20}}
        with patch.object(service, "urlopen") as call:
            call.return_value.__enter__.return_value = io.StringIO(json.dumps(payload))
            generated, usage = service.call_openai("test-model", "指示", "資料")
        request = call.call_args[0][0]
        self.assertEqual(request.full_url, "https://api.openai.com/v1/responses")
        self.assertFalse(json.loads(request.data)["store"])
        self.assertEqual(generated, "静かな朝。")
        self.assertEqual(usage["input_tokens"], 20)

    def test_preflight_checkpoint_failure_keeps_committed_post(self):
        self.prepare()
        checkpoint = service.generation_preflight.checkpoint
        calls = []
        def fail_after_generation(*args):
            calls.append(args)
            if len(calls) == 2:
                raise RuntimeError("storage failure")
            return checkpoint(*args)
        with patch.object(service.generation_preflight, "checkpoint", side_effect=fail_after_generation):
            self.assertEqual(self.tick()[0]["state"], "posted")
        self.assertEqual(len(self.request("GET", "/v1/posts")[1]["items"]), 1)
        self.assertEqual(service.catalog("JOBS")[0]["state"], "posted")

    def test_preflight_backs_off_failed_search_without_repeating_paid_calls(self):
        self.prepare()
        with patch.object(service, "search_specialty", side_effect=domain.Invalid("外部検索失敗")) as search:
            self.assertEqual(service.worker({"scheduledAt": self.now.isoformat()}, None)["state"], "failed")
            search.assert_called_once()
        with patch.object(service, "search_specialty") as search, patch.object(service, "call_openai") as body:
            result = service.worker({"scheduledAt": (self.now + timedelta(minutes=5)).isoformat()}, None)
            self.assertEqual(result.get("apiCalled"), False)
            search.assert_not_called(); body.assert_not_called()

    def test_thin_shared_feed_gets_one_supplement_and_keeps_seed_with_three_reference_limit(self):
        self.prepare()
        self.table.update_item(Key={'pk':'PERSONAS','sk':self.actor_id},
            UpdateExpression='SET externalSearchEnabled = :yes, externalSearchTopics = :topic',
            ExpressionAttributeValues={':yes':True, ':topic':'公開の研究'})
        seed = {'id':'feed-test-one','sha256':'one','kind':'publicFeed','title':'公開の見出し',
            'url':'https://example.org/news', 'excerpt':'date\n公開の見出し\nhttps://example.org/news\n'}
        extra = [{'id':'web-'+str(i),'sha256':'e'+str(i),'title':'公式資料','url':'https://example.org/source/'+str(i),'excerpt':'具体的な確認内容'} for i in range(2)]
        with patch.object(service.public_feeds, 'references', return_value=[seed]), patch.object(service, 'search_specialty', return_value=(extra,{'input_tokens':42})) as search, patch.object(service, 'call_openai', return_value=('確認できた具体的な内容を説明します。',{})) as body, patch.object(service.media, 'prepare', return_value=([],'disabled')):
            self.assertEqual(service.worker({'scheduledAt':self.now.isoformat()},None)['state'], 'posted')
        search.assert_called_once()
        post = service.query('POSTS')[0][0]
        self.assertEqual(len(post['sources']), 3)
        self.assertIn(seed['id'], [r['id'] for r in post['sources']])
        self.assertEqual(post['usage']['externalSearch']['input_tokens'], 42)

    def test_preflight_skips_before_all_paid_calls_and_new_source_unlocks(self):
        self.prepare()
        source = {"id": "feed-test", "sha256": "one", "title": "新情報", "excerpt": "公開情報"}
        with patch.object(service.public_feeds, "references", return_value=[source]), patch.object(service, "call_openai", return_value=("", {})):
            self.assertEqual(service.worker({"scheduledAt": self.now.isoformat()}, None)["state"], "skipped")
        checkpoint = service.get("GENERATION_PREFLIGHT", self.actor_id)
        with patch.object(service.public_feeds, "references", return_value=[source]), patch.object(service, "call_openai") as body, patch.object(service, "search_specialty") as search, patch.object(service.media, "prepare") as image, patch.object(service, "_request_openai_response") as transport:
            event = {"scheduledAt": (self.now + timedelta(minutes=5)).isoformat()}
            result = service.worker(event, None)
            self.assertEqual(result, {"state": "skipped", "errorCode": "preflight_unchanged_sources", "apiCalled": False})
            body.assert_not_called(); search.assert_not_called(); image.assert_not_called(); transport.assert_not_called()
        self.assertEqual(service.get("GENERATION_PREFLIGHT", self.actor_id), checkpoint)
        self.assertTrue(any(j.get("apiCalled") is False and j.get("errorCode") == "preflight_unchanged_sources" for j in service.catalog("JOBS")))
        with patch.object(service.public_feeds, "references", return_value=[{**source, "sha256": "two"}]), patch.object(service, "call_openai", return_value=("", {})) as body:
            self.assertEqual(service.worker({"scheduledAt": (self.now + timedelta(minutes=10)).isoformat()}, None)["state"], "skipped")
            body.assert_called_once()

    def test_skip_reason_is_saved_without_polluting_usage(self):
        self.prepare()
        with patch.object(service, "call_openai", return_value=("", {"_skipReason": "insufficient_sources", "input_tokens": 20})):
            self.assertEqual(service.worker({"scheduledAt": self.now.isoformat()}, None)["state"], "skipped")
        self.assertEqual(service.catalog("JOBS")[0]["errorCode"], "skip_insufficient_sources")
        self.assertEqual(self.request("GET", "/v1/posts")[1]["items"], [])

    def test_generation_diagnostics_without_response_text_storage(self):
        for payload, expected in [
            ({"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}}, "ai_output_limit"),
            ({"status": "incomplete", "incomplete_details": {"reason": "content_filter"}}, "ai_content_filter"),
            ({"status": "completed", "output": []}, "ai_empty_response"),
            ({"status": "completed", "output": [{"type": "message", "content": [{"type": "refusal", "refusal": "private"}]}]}, "ai_refusal"),
        ]:
            with self.subTest(expected=expected), patch.object(service, "_request_openai_response", return_value=payload):
                with self.assertRaisesRegex(domain.Invalid, expected):
                    service.call_openai("test", "指示", "資料")
        for reason in ["no_new_topic", "insufficient_sources", "repeated_topic"]:
            payload = {"status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": json.dumps({"body": "", "skipReason": reason})}]}]}
            with patch.object(service, "request_openai", return_value=payload):
                body, usage = service.call_openai("test", "指示", "資料")
            self.assertEqual(body, "")
            self.assertEqual(usage["_skipReason"], reason)
        with self.assertRaises(domain.Invalid):
            domain.parse_generated('{}')

    def test_busy_lease_prevents_parallel_generation_and_does_not_consume_attempt(self):
        self.prepare()
        self.table.put_item(Item={"pk": "SYSTEM", "sk": "WORKER_LEASE", "leaseUntil": int(self.now.timestamp()) + 180, "leaseOwner": "other"})
        result, call = self.tick()
        self.assertEqual(result["state"], "duplicate_or_limit")
        self.assertFalse(call.called)
        self.assertIsNone(service.get("DAILY", "2026-11-19"))
        self.assertEqual(service.get("SYSTEM", "WORKER_LEASE")["leaseOwner"], "other")

    def test_completed_generation_releases_lease(self):
        self.prepare()
        self.tick()
        lease = service.get("SYSTEM", "WORKER_LEASE")
        self.assertEqual(lease["leaseUntil"], 0)
        self.assertNotIn("leaseOwner", lease)

    def test_preflight_requires_no_owner_and_performs_no_data_access(self):
        with patch.object(service, "services", side_effect=AssertionError("データへアクセスしない")):
            self.assertEqual(self.request("OPTIONS", "/v1/settings", subject="")[0], 204)

    def test_empty_generation_does_not_create_post(self):
        self.prepare()
        self.assertEqual(self.tick("")[0]["state"], "skipped")
        self.assertEqual(service.catalog("JOBS")[0]["errorCode"], "skip_empty_body")
        self.assertEqual(self.request("GET", "/v1/posts")[1]["items"], [])


if __name__ == "__main__":
    unittest.main()
