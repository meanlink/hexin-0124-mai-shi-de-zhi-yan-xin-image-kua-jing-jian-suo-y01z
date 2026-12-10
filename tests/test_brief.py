from runtime.dispatch import invoke
from runtime.errors import BusinessError
from tests.support import ServiceCase, contains


class BriefTests(ServiceCase):
    def test_source_record_saved(self):
        result = invoke('open-rock-query', {'record_id': 'J-7-other', 'origin': 'C-12', 'start_cm': 1100, 'finish_cm': 1350, 'target_rock': 'shale', 'min_overlap': 65, 'tolerance': 12}, 'operator', self.database)
        contains(self, result, {'record_id': 'J-7-other', 'origin': 'C-12', 'start_cm': 1100, 'finish_cm': 1350, 'target_rock': 'shale', 'min_overlap': 65, 'tolerance': 12})

    def test_source_replay_is_idempotent(self):
        result = invoke('open-rock-query', {'record_id': 'J-7-other', 'origin': 'C-12', 'start_cm': 1100, 'finish_cm': 1350, 'target_rock': 'shale', 'min_overlap': 65, 'tolerance': 12}, 'operator', self.database)
        contains(self, result, {'revision': 1})
        result = invoke('open-rock-query', {'record_id': 'J-7-other', 'origin': 'C-12', 'start_cm': 1100, 'finish_cm': 1350, 'target_rock': 'shale', 'min_overlap': 65, 'tolerance': 12}, 'operator', self.database)
        contains(self, result, {'revision': 1})

    def test_invalid_source_value(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('open-rock-query', {'record_id': False, 'origin': 'C-12', 'start_cm': 1100, 'finish_cm': 1350, 'target_rock': 'shale', 'min_overlap': 65, 'tolerance': 12}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')

    def test_source_write_requires_editor(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('open-rock-query', {'record_id': 'J-7-other-denied', 'origin': 'C-12', 'start_cm': 1100, 'finish_cm': 1350, 'target_rock': 'shale', 'min_overlap': 65, 'tolerance': 12}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 403)
        self.assertEqual(rejected.exception.code, 'forbidden')

    def test_interval_stays_inside_source(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('open-rock-query', {'record_id': 'interval_stays_inside_source', 'origin': 'C-12', 'start_cm': 990, 'finish_cm': 1350, 'target_rock': 'shale', 'min_overlap': 40, 'tolerance': 12}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'extent')

    def test_reverse_window_refused(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('open-rock-query', {'record_id': 'reverse_window_refused', 'origin': 'C-12', 'start_cm': 1390, 'finish_cm': 1350, 'target_rock': 'shale', 'min_overlap': 40, 'tolerance': 12}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'extent')

    def test_different_lithology_needs_another_query(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('open-rock-query', {'record_id': 'different_lithology_needs_another_query', 'origin': 'C-12', 'start_cm': 1100, 'finish_cm': 1350, 'target_rock': 'silt', 'min_overlap': 40, 'tolerance': 12}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'lithology')

    def test_history_requires_write_role(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('history-brief', {'record_id': 'J-7-other'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 403)
        self.assertEqual(rejected.exception.code, 'forbidden')

    def test_new_record_has_history(self):
        result = invoke('open-rock-query', {'record_id': 'J-7-other', 'origin': 'C-12', 'start_cm': 1100, 'finish_cm': 1350, 'target_rock': 'shale', 'min_overlap': 65, 'tolerance': 12}, 'operator', self.database)
        contains(self, result, {'record_id': 'J-7-other', 'revision': 1})
        result = invoke('history-brief', {'record_id': 'J-7-other'}, 'operator', self.database)
        contains(self, result, {'revision': 1, 'next_revision': None, 'history': [{'revision': 1, 'snapshot': {'origin': 'C-12', 'start_cm': 1100, 'finish_cm': 1350, 'target_rock': 'shale', 'min_overlap': 65, 'tolerance': 12}}]})
        result = invoke('history-brief', {'record_id': 'J-7-other', 'after_revision': 1}, 'operator', self.database)
        contains(self, result, {'history': []})

    def test_partition_filter_rejects_non_value(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-brief', {'origin': True}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')
        result = invoke('list-brief', {'origin': 'C-12', 'after': 'zzzz'}, 'viewer', self.database)
        contains(self, result, {'items': [], 'next': None})

    def test_query_cursor_rejects_boolean(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-brief', {'limit': True}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-brief', {'after': []}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')

