"""学習の公開設定と既存clientのscope保護をAWS接続なしで確認する。"""
import importlib.util
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class LearningConfigurationTests(unittest.TestCase):
    def test_default_client_does_not_require_undeployed_scopes(self):
        value = load(ROOT / 'infra/template.py').template()
        self.assertEqual(value['Parameters']['LearningScopesReady']['Default'], 'false')
        resources = value['Resources']
        choice = resources['Client']['Properties']['AllowedOAuthScopes']['Fn::If']
        self.assertEqual(choice[2], ['openid', 'email', 'secondbrain/admin'])
        self.assertEqual(choice[1][-3:], ['learnleaf/article-read', 'learnleaf/state-read', 'learnleaf/state-write'])
        for name in ['AppClient', 'NotesClient']:
            self.assertFalse(any(s.startswith('learnleaf/') for s in resources[name]['Properties']['AllowedOAuthScopes']))
    def test_public_configuration_rejects_secrets_and_inexact_content_origin(self):
        validate = load(ROOT / 'web-learning/config.py').learning_config
        value = dict(enabled=False, stateWrite=False, apiUrl='https://api.example.test', contentOrigins=['https://bucket.example.test'])
        self.assertEqual(validate(value), value)
        for change in [dict(owner='private'), dict(contentOrigins=['https://bucket.test/path']), dict(apiUrl='https://user:secret@api.test'), dict(stateWrite='true')]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate({**value, **change})
