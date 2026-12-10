from runtime.dispatch import invoke
from runtime.errors import BusinessError
from tests.support import ServiceCase, contains


class BoreTests(ServiceCase):
    def test_source_record_saved(self):
        result = invoke('register-bore', {'record_id': 'BH-G7-other', 'site': 'Knoll-R', 'final_cm': 18000, 'collar_cm': 160, 'datum': 'kelly', 'condition': 'charted'}, 'operator', self.database)
        contains(self, result, {'record_id': 'BH-G7-other', 'site': 'Knoll-R', 'final_cm': 18000, 'collar_cm': 160, 'datum': 'kelly', 'condition': 'charted'})

    def test_source_replay_is_idempotent(self):
        result = invoke('register-bore', {'record_id': 'BH-G7-other', 'site': 'Knoll-R', 'final_cm': 18000, 'collar_cm': 160, 'datum': 'kelly', 'condition': 'charted'}, 'operator', self.database)
        contains(self, result, {'revision': 1})
        result = invoke('register-bore', {'record_id': 'BH-G7-other', 'site': 'Knoll-R', 'final_cm': 18000, 'collar_cm': 160, 'datum': 'kelly', 'condition': 'charted'}, 'operator', self.database)
        contains(self, result, {'revision': 1})

    def test_invalid_source_value(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('register-bore', {'record_id': False, 'site': 'Knoll-R', 'final_cm': 18000, 'collar_cm': 160, 'datum': 'kelly', 'condition': 'charted'}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')

    def test_source_write_requires_editor(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('register-bore', {'record_id': 'BH-G7-other-denied', 'site': 'Knoll-R', 'final_cm': 18000, 'collar_cm': 160, 'datum': 'kelly', 'condition': 'charted'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 403)
        self.assertEqual(rejected.exception.code, 'forbidden')

    def test_wrong_zero_for_collar(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('register-bore', {'record_id': 'wrong_zero_for_collar', 'site': 'Ridge-E', 'final_cm': 18000, 'collar_cm': 160, 'datum': 'collar', 'condition': 'charted'}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'datum')

    def test_short_source_outside_scale(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('register-bore', {'record_id': 'short_source_outside_scale', 'site': 'Ridge-E', 'final_cm': 50, 'collar_cm': 160, 'datum': 'kelly', 'condition': 'charted'}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'depth')

    def test_isolated_intake_denied(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('register-bore', {'record_id': 'isolated_intake_denied', 'site': 'Ridge-E', 'final_cm': 18000, 'collar_cm': 160, 'datum': 'kelly', 'condition': 'isolated'}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'condition')

    def test_history_requires_write_role(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('history-bore', {'record_id': 'BH-G7-other'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 403)
        self.assertEqual(rejected.exception.code, 'forbidden')

    def test_new_record_has_history(self):
        result = invoke('register-bore', {'record_id': 'BH-G7-other', 'site': 'Knoll-R', 'final_cm': 18000, 'collar_cm': 160, 'datum': 'kelly', 'condition': 'charted'}, 'operator', self.database)
        contains(self, result, {'record_id': 'BH-G7-other', 'revision': 1})
        result = invoke('history-bore', {'record_id': 'BH-G7-other'}, 'operator', self.database)
        contains(self, result, {'revision': 1, 'next_revision': None, 'history': [{'revision': 1, 'snapshot': {'site': 'Knoll-R', 'final_cm': 18000, 'collar_cm': 160, 'datum': 'kelly', 'condition': 'charted'}}]})
        result = invoke('history-bore', {'record_id': 'BH-G7-other', 'after_revision': 1}, 'operator', self.database)
        contains(self, result, {'history': []})

    def test_partition_filter_rejects_non_value(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-bore', {'site': True}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')
        result = invoke('list-bore', {'site': 'Knoll-R', 'after': 'zzzz'}, 'viewer', self.database)
        contains(self, result, {'items': [], 'next': None})

    def test_query_cursor_rejects_boolean(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-bore', {'limit': True}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-bore', {'after': []}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')

