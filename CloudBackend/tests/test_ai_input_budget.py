import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import domain
import service

class AIInputBudgetTests(unittest.TestCase):
    def test_boundary_preserves_exact_input_and_instructions_are_counted(self):
        payload = {'input': 'a' * domain.MAX_AI_INPUT_CHARACTERS}
        self.assertEqual(json.loads(domain.encode_ai_request(payload)), payload)
        with self.assertRaises(domain.Invalid):
            domain.encode_ai_request({**payload, 'instructions': 'x'})
        # UTF-8のJSON全体が超過するケースも拒否する。
        with self.assertRaises(domain.Invalid):
            domain.encode_ai_request({'input': '\U0001f642' * domain.MAX_AI_INPUT_CHARACTERS})

    def test_oversized_request_never_reads_secrets_or_calls_network(self):
        with patch.object(service, 'services') as services, patch.object(service, 'urlopen') as network:
            with self.assertRaises(domain.Invalid) as error:
                service.request_openai({'input': 'private-content' * 20_000})
            services.assert_not_called()
            network.assert_not_called()
            self.assertNotIn('private-content', str(error.exception))

    def test_valid_request_reaches_transport_without_rewriting_original(self):
        secret = MagicMock()
        secret.get_secret_value.return_value = {'SecretString': 'sk-test'}
        payload = {'model': 'test', 'input': '  原文\n資料  ', 'instructions': '日本語で説明'}
        with patch.object(service, 'services', return_value=(None, None, secret)), patch.dict(service.os.environ, {'SECRET_ARN': 'test'}), patch.object(service, 'urlopen', return_value=io.BytesIO(b'{"status":"completed"}')) as network:
            self.assertEqual(service.request_openai(payload), {'status': 'completed'})
            self.assertEqual(json.loads(network.call_args.args[0].data), payload)
