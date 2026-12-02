import hashlib
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import media

class ImageProbabilityTests(unittest.TestCase):
    def prepare(self, draw, percent=10, enabled=True, article=False, fail_read=False):
        identity = next(str(i) for i in range(100000) if int(hashlib.sha256(str(i).encode()).hexdigest(), 16) % 100 == draw)
        table, s3, secrets = MagicMock(), MagicMock(), MagicMock()
        table.get_item.return_value = {'Item': {'probabilityPercent': percent}}
        if fail_read:
            table.get_item.side_effect = RuntimeError('policy unavailable')
        secrets.get_secret_value.return_value = {'SecretString': 'test-key'}
        actor = {'name': '風景画家', 'accountRole': 'editorial', 'generateImages': enabled, 'imageCount': 1}
        with patch.object(media, 'reserve', return_value=1) as reserve, patch.object(media, 'generate', return_value=[b'\xff\xd8\xfftest']) as generate:
            result = media.prepare(actor, '本文', identity, datetime(2026,11,20,tzinfo=timezone.utc), table, s3, secrets, 'bucket', 'secret', article_header=article)
            return result, reserve.call_count, generate.call_count, s3.put_object.call_count

    def test_ten_percent_boundary_and_explicit_editorial_opt_in(self):
        result, reserve, generate, stored = self.prepare(9)
        self.assertEqual(result[1], 'ready')
        self.assertEqual((reserve, generate, stored), (1,1,1))
        for draw in (10,99):
            for _ in range(2):
                result, reserve, generate, stored = self.prepare(draw)
                self.assertEqual(result, ([], 'skipped_probability'))
                self.assertEqual((reserve, generate, stored), (0,0,0))

    def test_off_and_invalid_policy_never_consume_image_budget(self):
        for percent, enabled in ((10,False),(0,True),(True,True),(-1,True),(101,True),('10',True)):
            result, reserve, generate, stored = self.prepare(0,percent,enabled)
            self.assertEqual((reserve, generate, stored), (0,0,0))

    def test_blog_header_bypasses_normal_post_probability(self):
        result, reserve, generate, stored = self.prepare(99,0,False,True)
        self.assertEqual(result[1], 'ready')
        self.assertEqual((reserve, generate, stored), (1,1,1))

    def test_policy_read_failure_returns_image_failure_without_raising(self):
        result, reserve, generate, stored = self.prepare(0,fail_read=True)
        self.assertEqual(result, ([], 'failed'))
        self.assertEqual((reserve, generate, stored), (0,0,0))
