import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import test_backend as backend
from moto import mock_aws
import service
import normal_rotation as rotation


@mock_aws
class RotationTests(unittest.TestCase):
    setUp = backend.BackendTests.setUp
    tearDown = backend.BackendTests.tearDown

    def test_priority_slots_do_not_lose_normal_turn_and_roster_changes_keep_order(self):
        actors = [{'id': identity} for identity in ['a', 'b', 'c']]
        actor, action = rotation.choose(service, actors, 1)
        self.assertEqual(actor['id'], 'a')
        service.transaction([action])
        # 報告・緊急枠で時間だけ進んでも、次の通常担当はb。
        actor, action = rotation.choose(service, actors, 99)
        self.assertEqual(actor['id'], 'b')
        service.transaction([action])
        actor, _ = rotation.choose(service, [{'id':'a'}, {'id':'d'}], 100)
        self.assertEqual(actor['id'], 'd')

    def test_failed_reservation_rolls_back_cursor_and_duplicate_claim_is_rejected(self):
        actors = [{'id':'a'}, {'id':'b'}]
        _, action = rotation.choose(service, actors, 1)
        service.transaction([action])
        with self.assertRaises(Exception):
            service.transaction([action])
        _, next_action = rotation.choose(service, actors, 2)
        with self.assertRaises(Exception):
            service.transaction([next_action, {'ConditionCheck': {'Key': {'pk':'SYSTEM','sk':'MISSING'}, 'ConditionExpression':'attribute_exists(pk)'}}])
        self.assertEqual(service.get('SYSTEM', 'NORMAL_ROTATION')['lastPersonaId'], 'a')

    def test_skipped_daily_limit_advances_without_job_or_attempt(self):
        actors = [{'id':'a'}, {'id':'b'}]
        _, action = rotation.choose(service, actors, 1)
        self.assertTrue(rotation.skip(service, action))
        actor, _ = rotation.choose(service, actors, 1)
        self.assertEqual(actor['id'], 'b')
        self.assertEqual(service.catalog('JOBS'), [])
        self.assertEqual(service.catalog('DAILY'), [])
