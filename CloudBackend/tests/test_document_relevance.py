"""無関係な作業ログを自動投稿へ混入させない境界。"""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from domain import select_documents, source_settings, Invalid
import service
from unittest.mock import patch
from datetime import datetime, timezone

class DocumentRelevanceTests(unittest.TestCase):
    def test_unrelated_and_empty_topics_do_not_read_documents(self):
        items = [{"id": "log", "title": "SQLite migration", "updatedAt": "2026-11-19"}]
        self.assertEqual(select_documents(items, "音楽"), [])
        self.assertEqual(select_documents(items, ""), [])

    def test_matching_documents_are_ranked_and_limited(self):
        items = [{"id": str(i), "title": "音楽", "preview": "録音", "updatedAt": str(i)} for i in range(5)]
        items.append({"id": "unrelated", "title": "作業ログ", "updatedAt": "9999"})
        self.assertEqual([d["id"] for d in select_documents(items, "音楽 録音")], ["4", "3", "2"])

class SpecialtySearchTests(unittest.TestCase):
    def test_settings_validation_and_safe_defaults(self):
        self.assertEqual(source_settings({})["documentIds"], [])
        self.assertFalse(source_settings({})["externalSearchEnabled"])
        for value in ({"externalSearchEnabled": "yes"}, {"externalSearchEnabled": True},
                      {"documentIds": ["bad"]}, {"externalSearchDomains": ["https://swift.org"]},
                      {"externalSearchDomains": ["localhost"]}, {"externalSearchDomains": [123]}):
            with self.assertRaises(Invalid):
                source_settings(value)

    def test_search_receives_only_public_topic_and_limits_tool_calls(self):
        now = datetime.now(timezone.utc)
        actor = {"externalSearchEnabled": True, "externalSearchTopics": "Swift releases", "externalSearchDomains": ["swift.org"],
                 "instructions": "private-character", "name": "private-name", "topics": "private-interest", "documentIds": []}
        data = {"output": [{"type": "web_search_call", "status": "completed"},
                 {"type": "message", "content": [{"type": "output_text", "text": "公開の要点", "annotations": [
                 {"type": "url_citation", "url": "https://swift.org/news/", "title": "Swift"}]}]}]}
        with patch.object(service, "request_openai", return_value=data) as call:
            refs, _ = service.search_specialty(actor, "test-model", now)
        payload = call.call_args[0][0]
        self.assertIn("Swift releases", payload["input"])
        self.assertNotIn("private-", str(payload))
        self.assertEqual(payload["max_tool_calls"], 1)
        self.assertEqual(payload["tools"][0]["filters"]["allowed_domains"], ["swift.org"])
        self.assertEqual(refs[0]["url"], "https://swift.org/news/")
        with patch.object(service, "request_openai") as call:
            self.assertEqual(service.search_specialty({}, "test-model", now), ([], {}))
            call.assert_not_called()
        data["output"][0]["status"] = "failed"
        with self.assertRaises(Invalid):
            service.search_references(data, now)
        data["output"][0]["status"] = "completed"
        for url in ("http://swift.org/", "https://127.0.0.1/", "https://swift.org.attacker.com/", "https://user:password@swift.org/"):
            data["output"][1]["content"][0]["annotations"][0]["url"] = url
            with self.assertRaises(Invalid):
                service.search_references(data, now, ["swift.org"])
