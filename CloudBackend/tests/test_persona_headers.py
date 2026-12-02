import unittest
from moto import mock_aws
import test_backend as fixture
import persona_headers
import persona_backup
import service


@mock_aws
class PersonaHeaderTests(unittest.TestCase):
    setUp = fixture.BackendTests.setUp
    tearDown = fixture.BackendTests.tearDown
    request = fixture.BackendTests.request
    app_request = fixture.BackendTests.app_request

    def test_save_read_legacy_update_conflict_and_reset(self):
        path = '/v1/personas/' + self.actor_id
        value = dict(name='凪', instructions='静か', enabled=True, revision=0, headerTemplateId='sakura')
        self.assertEqual(self.request('PUT', path, value)[0], 200)
        self.assertEqual(self.app_request('GET', '/v1/app/personas/' + self.actor_id)[1]['headerTemplateId'], 'sakura')
        del value['headerTemplateId']
        value['revision'] = 1
        self.assertEqual(self.request('PUT', path, value)[0], 200)
        self.assertEqual(service.get('PERSONAS', self.actor_id)['headerTemplateId'], 'sakura')
        self.assertEqual(self.request('PUT', path, dict(value, headerTemplateId='night'))[0], 409)
        self.assertEqual(service.get('PERSONAS', self.actor_id)['headerTemplateId'], 'sakura')
        value.update(revision=2, headerTemplateId='')
        self.assertEqual(self.request('PUT', path, value)[0], 200)
        self.assertEqual(service.get('PERSONAS', self.actor_id)['headerTemplateId'], '')

    def test_invalid_ids_do_not_write(self):
        for invalid in ['https://example.org/a.svg', '../night', 'unknown', None, 1, []]:
            result = self.request('PUT', '/v1/personas/' + self.actor_id,
                                  dict(name='凪', instructions='静か', enabled=True, revision=0, headerTemplateId=invalid))
            self.assertEqual(result[0], 400)
            self.assertIsNone(service.get('PERSONAS', self.actor_id))

    def test_all_templates_round_trip_backup_validation(self):
        self.assertEqual(len(persona_headers.TEMPLATE_IDS), 20)
        for identity in persona_headers.TEMPLATE_IDS | {''}:
            value = dict(id=self.actor_id, name='凪', instructions='静か', enabled=True, headerTemplateId=identity)
            self.assertEqual(persona_backup.canonical(value)['headerTemplateId'], identity)
