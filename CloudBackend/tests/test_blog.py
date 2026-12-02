import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timezone
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import blog
import service
from domain import Invalid

class BlogTests(unittest.TestCase):
    def response(self, value):
        return {'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': json.dumps(value)}]}]}

    def test_html_escapes_generated_content_and_preserves_sources(self):
        result = blog.generate({'name': '<img src=x>', 'instructions': ''}, [{'id': 'a', 'body': '材料'}], 'mock',
            lambda p: self.response({'title': '<script>alert(1)</script>', 'sections': [{'heading': '章', 'body': '<iframe src=x>'}] * 2}))
        self.assertNotIn('<script>', result['html'])
        self.assertNotIn('<iframe', result['html'])
        self.assertIn('&lt;script&gt;', result['html'])
        self.assertEqual(result['sourcePostIds'], ['a'])

    def test_invalid_article_rejected(self):
        for value in ({'title': '', 'sections': []}, {'title': '記事', 'sections': [{'heading': '章', 'body': 3}]*2}):
            with self.assertRaises(Invalid):
                blog.generate({'name': '人物'}, [], 'mock', lambda p: self.response(value))

    def test_quiet_hours_skip_before_ai_or_persona_reads(self):
        for hour, expected in [(17, 'quiet_hours'), (22, 'quiet_hours')]:
            now = datetime(2026, 11, 19, hour, tzinfo=timezone.utc)
            with patch.object(service, 'datetime') as clock, patch.object(service, 'services', return_value=(None, None, None)), patch.object(service, 'get', return_value={'enabled': True}), patch.object(service, 'catalog') as catalog:
                clock.now.return_value = now
                clock.fromisoformat.side_effect = datetime.fromisoformat
                # 監視・毎時天気は夜間も動くため、休止対象の通常生成層を検証する。
                self.assertEqual(service._ordinary_worker({'scheduledAt': now.isoformat()}, None)['state'], expected)
                catalog.assert_not_called()

