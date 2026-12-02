import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/notes_daemon.py'
spec = importlib.util.spec_from_file_location('notes_daemon', SCRIPT)
notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notes)


class NotesSyncTests(unittest.TestCase):
    def test_inventory_rejects_unavailable_partial_and_empty_sources(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaises(ValueError):
                notes.inventory(root)
            (root / 'note.md').write_text('本文')
            (root / '.secret.md').write_text('除外')
            (root / 'link.md').symlink_to('/etc/hosts')
            self.assertEqual(list(notes.inventory(root)), ['mac-notes/note.md'])
            (root / '.missing.md.icloud').touch()
            with self.assertRaises(ValueError):
                notes.inventory(root)

    def test_unchanged_files_do_not_upload_and_removal_waits_a_day(self):
        remote = [{'id': 'one', 'sourcePath': 'mac-notes/a.md', 'sha256': 'same', 'revision': 2},
                  {'id': 'two', 'sourcePath': 'mac-notes/b.md', 'sha256': 'old', 'revision': 1}]
        calls = []
        def api(method, path, body=None):
            calls.append((method, path, body))
            return {'items': remote} if method == 'GET' else {}
        files = {'mac-notes/a.md': {'content': '内容', 'title': 'a.md', 'sha256': 'same'}}
        state, updated, deleted = notes.reconcile(files, {}, api, 100)
        self.assertEqual((updated, deleted), (0, 0))
        self.assertEqual([c[0] for c in calls], ['GET'])
        calls.clear()
        state, _, deleted = notes.reconcile(files, state, api, 86500)
        self.assertEqual(deleted, 1)
        self.assertEqual(calls[-1], ('DELETE', '/v1/machine/documents/two', {'revision': 1}))

    def test_daily_reconcile_skipped_without_any_aws_request(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'notes'; source.mkdir()
            (source / 'a.md').write_text('資料')
            state = root / 'state.json'
            config = {'folder': str(source), 'apiUrl': 'https://abc.execute-api.ap-northeast-1.amazonaws.com', 'region': 'ap-northeast-1'}
            api = lambda method, path, body=None: {'items': []} if method == 'GET' else {}
            with patch.object(notes, 'signed_api', return_value=api) as connect:
                notes.run(config, state, apply=True)
                self.assertEqual(connect.call_count, 1)
                notes.run(config, state, apply=True)
                self.assertEqual(connect.call_count, 1)

    def test_large_disappearance_never_deletes(self):
        remote = [{'id': str(i), 'sourcePath': f'mac-notes/{i}.md', 'sha256': 'hash', 'revision': 1} for i in range(20)]
        calls = []
        def api(method, path, body=None):
            calls.append(method)
            return {'items': remote}
        with self.assertRaises(ValueError):
            notes.reconcile({}, {'missingSince': {i['sourcePath']: 0 for i in remote}}, api, 90000)
        self.assertEqual(calls, ['GET'])
