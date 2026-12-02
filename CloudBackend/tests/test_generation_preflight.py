import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import generation_preflight as p


class PreflightTests(unittest.TestCase):
    def test_fingerprint_ignores_fetch_time_but_tracks_content_and_settings(self):
        actor = {'id': 'a', 'revision': 1}
        config = {'model': 'test', 'revision': 1}
        source = {'id': 'feed-a', 'sha256': 'one', 'checkedAt': 'old', 'excerpt': 'old check time'}
        digest = p.fingerprint(actor, config, [], [source], None)
        self.assertEqual(digest, p.fingerprint(actor, config, [], [{**source, 'checkedAt': 'new', 'excerpt': 'new check time'}], None))
        self.assertNotEqual(digest, p.fingerprint(actor, config, [], [source], None, source_policy='thin-feed-evidence-v1'))
        for a, c, docs, sources in [
            ({**actor, 'revision': 2}, config, [], [source]),
            (actor, {**config, 'model': 'other'}, [], [source]),
            (actor, config, [{'id': 'd', 'sha256': 'new'}], [source]),
            (actor, config, [], [{**source, 'sha256': 'new'}]),
            (actor, config, [], []),
        ]:
            self.assertNotEqual(digest, p.fingerprint(a, c, docs, sources, None))

    def test_waits_are_bounded_and_new_input_bypasses_wait(self):
        for state, news, sources, seconds in [('posted', True, True, 86400), ('posted', True, False, 21600),
            ('skipped', False, False, 21600), ('repeated', False, True, 21600), ('running', False, False, 1800),
            ('posted', False, False, 0), ('cancelled', True, True, 0)]:
            with self.subTest(state=state, news=news, sources=sources):
                record = p.checkpoint('a', 'digest', 1000, state, news, sources)
                self.assertEqual(record['retryAfter'], 1000 + seconds)
                self.assertIsNone(p.reason(record, 'changed', 1001))
                self.assertIsNone(p.reason(record, 'digest', 999))
                self.assertIsNone(p.reason(record, 'digest', 1000 + seconds))
                if seconds:
                    self.assertEqual(p.reason(record, 'digest', 1000 + seconds - 1), 'preflight_unchanged_sources')
        self.assertIsNone(p.reason({}, 'digest', 1000))
