import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import domain
import service


class PersonaHistoryTests(unittest.TestCase):
    def test_existing_persona_history_is_bounded_and_needs_no_global_read(self):
        history = [{'id': str(i), 'createdAt': '2026-11-19', 'body': '履歴'} for i in range(20)]
        with patch.object(service, 'get', return_value={'items': history}), patch.object(service, 'query') as query:
            self.assertEqual(len(service.persona_history('actor')), 12)
            query.assert_not_called()

    def test_first_read_finds_own_posts_beyond_latest_ten_and_is_bounded(self):
        own = {'id': 'own', 'personaId': 'actor', 'createdAt': '2026-11-18', 'body': '本人の過去投稿'}
        other = {'id': 'other', 'personaId': 'another', 'createdAt': '2026-11-19', 'body': '他の人物'}
        with patch.object(service, 'get', return_value=None), patch.object(service, 'query', side_effect=[([other], {'pk': 'POSTS', 'sk': 'cursor'}), ([own], None)]) as query:
            self.assertEqual([p['id'] for p in service.persona_history('ACTOR')], ['own'])
            self.assertEqual(query.call_count, 2)
        with patch.object(service, 'get', return_value=None), patch.object(service, 'query', return_value=([other], {'pk': 'POSTS', 'sk': 'cursor'})) as query:
            self.assertEqual(service.persona_history('actor'), [])
            self.assertEqual(query.call_count, 5)

    def test_duplicate_guard_handles_punctuation_and_near_rewrites_but_allows_new_point(self):
        old = '知らない仕組みは、まず入力・処理・出力の3つに分けて見てみよう。身近な道具を選ぶのが入口です。'
        history = [{'body': old}]
        self.assertTrue(service.repeats_persona_post(old.replace('、', ' ').replace('。', '!'), history))
        self.assertTrue(service.repeats_persona_post(old.replace('道具', '機器'), history))
        self.assertFalse(service.repeats_persona_post(old.replace('道具', '機器'), history, allow_updates=True))
        self.assertFalse(service.repeats_persona_post('この仕組み、便利になるほど失敗した理由が見えなくなるところが気になる。', history))

    def test_prompt_separates_persona_history_limits_input_and_scopes_pilot(self):
        actor = {'id': '5AE213F2-7463-4B41-AED7-EC64814D3282', 'name': 'ナビィ', 'instructions': '解説', 'topics': '技術'}
        own = [{'id': 'old', 'createdAt': '2026-11-18', 'body': 'あ' * 4000}] * 20
        instruction, prompt, _ = domain.build_prompt(actor, [], ['他の人物'], persona_recent=own)
        import json
        content = json.loads(prompt)
        self.assertEqual(len(content['personaRecentPosts']), 12)
        self.assertEqual(len(content['personaRecentPosts'][0]['body']), 700)
        self.assertIn('毎回の義務ではない', instruction)
        self.assertIn('新しい視点や根拠がなければ', instruction)
        self.assertEqual(domain.pilot_guidance('other'), '')
