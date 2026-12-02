"""ISS-013: 合成データのみ。AWS・認証・原本にはアクセスしない。"""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('notes_signal_subject', Path(__file__).resolve().parents[1] / 'scripts/notes_daemon.py')
notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notes)


class SignalTests(unittest.TestCase):
    def test_outcomes_and_preserved_success_times(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'signal.json'
            def execute(outcome, start):
                with patch.object(notes, 'run', return_value=outcome):
                    notes.run_observed({}, Path(directory) / 'unused', path, clock=iter([start, start+1]).__next__)
                return json.loads(path.read_text())
            synced = execute('synced', 100)
            self.assertEqual(synced['lastCloudReconcileSucceededAt'], 101)
            unchanged = execute('unchanged', 200)
            self.assertEqual(unchanged['status'], 'unchanged')
            self.assertEqual(unchanged['lastLocalCheckSucceededAt'], 201)
            self.assertEqual(unchanged['lastCloudReconcileSucceededAt'], 101)
            with patch.object(notes, 'run', side_effect=ValueError('SECRET document body')):
                with self.assertRaises(ValueError):
                    notes.run_observed({}, Path(directory) / 'unused', path, clock=iter([300, 301]).__next__)
            failed = json.loads(path.read_text())
            self.assertEqual(failed['status'], 'failed')
            self.assertEqual(failed['lastLocalCheckSucceededAt'], 201)
            self.assertEqual(failed['lastCloudReconcileSucceededAt'], 101)
            self.assertNotIn('SECRET', path.read_text())
            self.assertEqual(set(failed), {'schemaVersion', 'status', *notes.SIGNAL_TIMES})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_expectation_and_legacy_never_infer_failure_from_age(self):
        signal = {'schemaVersion': 1, 'status': 'unchanged', 'attemptStartedAt': 200,
                  'attemptFinishedAt': 201, 'lastCloudReconcileSucceededAt': 1}
        for expected, since, want in [(True,100,'unchanged'), (False,100,'not_expected'),
                                      (None,100,'unknown'), (True,300,'unknown')]:
            with self.subTest(expected=expected, since=since):
                self.assertEqual(notes.signal_for_monitor(signal, expected=expected, expected_since=since)['status'], want)
        self.assertEqual(notes.signal_for_monitor({'lastReconcile':1}, expected=True, expected_since=0)['status'], 'unknown')
        signal.update(status='failed')
        self.assertEqual(notes.signal_for_monitor(signal, expected=True, expected_since=100)['status'], 'failed')
        signal.update(attemptFinishedAt=199)
        self.assertEqual(notes.signal_for_monitor(signal, expected=True, expected_since=100)['status'], 'unknown')

    def test_legacy_and_foreign_fields_not_carried_forward(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'signal.json'
            path.write_text(json.dumps({'lastReconcile':1, 'content':'SECRET'}))
            with patch.object(notes, 'run', return_value='unchanged'):
                notes.run_observed({}, Path(directory)/'unused', path, clock=lambda:100)
            self.assertNotIn('SECRET', path.read_text())
            self.assertIsNone(json.loads(path.read_text())['lastCloudReconcileSucceededAt'])

    def test_real_run_branches_with_synthetic_inventory_and_api(self):
        files = {'mac-notes/fake.md': {'sha256':'hash', 'title':'fake', 'content':'synthetic'}}
        config = {'folder':'/synthetic-only', 'apiUrl':'https://fake.execute-api.ap-northeast-1.amazonaws.com', 'region':'ap-northeast-1'}
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)/'state.json'
            signal = Path(directory)/'signal.json'
            with patch.object(notes, 'inventory', return_value=files), patch.object(notes, 'signed_api', return_value=lambda *args: {'items':[]}) as api, patch('builtins.print'):
                self.assertEqual(notes.run_observed(config,state,signal), 'synced')
                self.assertEqual(notes.run_observed(config,state,signal), 'unchanged')
                self.assertEqual(api.call_count,1)
            with patch.object(notes, 'inventory', side_effect=ValueError('synthetic failure')):
                with self.assertRaises(ValueError): notes.run_observed(config,state,signal)
            self.assertEqual(json.loads(signal.read_text())['status'],'failed')
