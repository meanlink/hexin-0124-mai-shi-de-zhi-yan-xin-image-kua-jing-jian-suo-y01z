from runtime.dispatch import invoke
from runtime.errors import BusinessError
from tests.support import ServiceCase, contains


class CoreTests(ServiceCase):
    def test_source_record_saved(self):
        result = invoke('ingest-core', {'record_id': 'C-12-other', 'bore': 'BH-G7', 'top_cm': 2000, 'bottom_cm': 2400, 'recovery': 90, 'rock': 'shale'}, 'operator', self.database)
        contains(self, result, {'record_id': 'C-12-other', 'bore': 'BH-G7', 'top_cm': 2000, 'bottom_cm': 2400, 'recovery': 90, 'rock': 'shale'})

    def test_source_replay_is_idempotent(self):
        result = invoke('ingest-core', {'record_id': 'C-12-other', 'bore': 'BH-G7', 'top_cm': 2000, 'bottom_cm': 2400, 'recovery': 90, 'rock': 'shale'}, 'operator', self.database)
        contains(self, result, {'revision': 1})
        result = invoke('ingest-core', {'record_id': 'C-12-other', 'bore': 'BH-G7', 'top_cm': 2000, 'bottom_cm': 2400, 'recovery': 90, 'rock': 'shale'}, 'operator', self.database)
        contains(self, result, {'revision': 1})

    def test_invalid_source_value(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('ingest-core', {'record_id': False, 'bore': 'BH-G7', 'top_cm': 2000, 'bottom_cm': 2400, 'recovery': 90, 'rock': 'shale'}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')

    def test_source_write_requires_editor(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('ingest-core', {'record_id': 'C-12-other-denied', 'bore': 'BH-G7', 'top_cm': 2000, 'bottom_cm': 2400, 'recovery': 90, 'rock': 'shale'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 403)
        self.assertEqual(rejected.exception.code, 'forbidden')

    def test_core_cannot_exceed_log(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('ingest-core', {'record_id': 'core_cannot_exceed_log', 'bore': 'BH-G7', 'top_cm': 1000, 'bottom_cm': 19000, 'recovery': 90, 'rock': 'shale'}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'depth')

    def test_backwards_core_denied(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('ingest-core', {'record_id': 'backwards_core_denied', 'bore': 'BH-G7', 'top_cm': 1800, 'bottom_cm': 1800, 'recovery': 90, 'rock': 'shale'}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'depth')

    def test_reject_fragmented_core(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('ingest-core', {'record_id': 'reject_fragmented_core', 'bore': 'BH-G7', 'top_cm': 1000, 'bottom_cm': 1800, 'recovery': 32, 'rock': 'shale'}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'recovery')

    def test_history_requires_write_role(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('history-core', {'record_id': 'C-12-other'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 403)
        self.assertEqual(rejected.exception.code, 'forbidden')

    def test_new_record_has_history(self):
        result = invoke('ingest-core', {'record_id': 'C-12-other', 'bore': 'BH-G7', 'top_cm': 2000, 'bottom_cm': 2400, 'recovery': 90, 'rock': 'shale'}, 'operator', self.database)
        contains(self, result, {'record_id': 'C-12-other', 'revision': 1})
        result = invoke('history-core', {'record_id': 'C-12-other'}, 'operator', self.database)
        contains(self, result, {'revision': 1, 'next_revision': None, 'history': [{'revision': 1, 'snapshot': {'bore': 'BH-G7', 'top_cm': 2000, 'bottom_cm': 2400, 'recovery': 90, 'rock': 'shale'}}]})
        result = invoke('history-core', {'record_id': 'C-12-other', 'after_revision': 1}, 'operator', self.database)
        contains(self, result, {'history': []})

    def test_partition_filter_rejects_non_value(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-core', {'bore': True}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')
        result = invoke('list-core', {'bore': 'BH-G7', 'after': 'zzzz'}, 'viewer', self.database)
        contains(self, result, {'items': [], 'next': None})

    def test_query_cursor_rejects_boolean(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-core', {'limit': True}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-core', {'after': []}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')

