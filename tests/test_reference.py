from runtime.dispatch import invoke
from runtime.errors import BusinessError
from tests.support import ServiceCase, contains


class ReferenceTests(ServiceCase):
    def test_source_record_saved(self):
        result = invoke('file-rock-reference', {'record_id': 'E-41-other', 'brief': 'J-7', 'cited_run': 'L-90', 'reviewer': '白子', 'max_residual': 8}, 'operator', self.database)
        contains(self, result, {'record_id': 'E-41-other', 'brief': 'J-7', 'cited_run': 'L-90', 'reviewer': '白子', 'max_residual': 8})

    def test_source_replay_is_idempotent(self):
        result = invoke('file-rock-reference', {'record_id': 'E-41-other', 'brief': 'J-7', 'cited_run': 'L-90', 'reviewer': '白子', 'max_residual': 8}, 'operator', self.database)
        contains(self, result, {'revision': 1})
        result = invoke('file-rock-reference', {'record_id': 'E-41-other', 'brief': 'J-7', 'cited_run': 'L-90', 'reviewer': '白子', 'max_residual': 8}, 'operator', self.database)
        contains(self, result, {'revision': 1})

    def test_invalid_source_value(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('file-rock-reference', {'record_id': False, 'brief': 'J-7', 'cited_run': 'L-90', 'reviewer': '白子', 'max_residual': 8}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')

    def test_source_write_requires_editor(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('file-rock-reference', {'record_id': 'E-41-other-denied', 'brief': 'J-7', 'cited_run': 'L-90', 'reviewer': '白子', 'max_residual': 8}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 403)
        self.assertEqual(rejected.exception.code, 'forbidden')

    def test_same_bore_is_not_an_independent_reference(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('file-rock-reference', {'record_id': 'same_bore_is_not_an_independent_reference', 'brief': 'J-7', 'cited_run': 'L-89', 'reviewer': '高弈', 'max_residual': 8}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 409)
        self.assertEqual(rejected.exception.code, 'reference_stale')

    def test_receipt_can_require_stronger_residual(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('file-rock-reference', {'record_id': 'receipt_can_require_stronger_residual', 'brief': 'J-7', 'cited_run': 'L-90', 'reviewer': '高弈', 'max_residual': 2}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 409)
        self.assertEqual(rejected.exception.code, 'reference_stale')

    def test_missing_query_rejected(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('file-rock-reference', {'record_id': 'missing_query_rejected', 'brief': 'unknown', 'cited_run': 'L-90', 'reviewer': '高弈', 'max_residual': 8}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'reference')

    def test_history_requires_write_role(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('history-reference', {'record_id': 'E-41-other'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 403)
        self.assertEqual(rejected.exception.code, 'forbidden')

    def test_new_record_has_history(self):
        result = invoke('file-rock-reference', {'record_id': 'E-41-other', 'brief': 'J-7', 'cited_run': 'L-90', 'reviewer': '白子', 'max_residual': 8}, 'operator', self.database)
        contains(self, result, {'record_id': 'E-41-other', 'revision': 1})
        result = invoke('history-reference', {'record_id': 'E-41-other'}, 'operator', self.database)
        contains(self, result, {'revision': 1, 'next_revision': None, 'history': [{'revision': 1, 'snapshot': {'brief': 'J-7', 'cited_run': 'L-90', 'reviewer': '白子', 'max_residual': 8}}]})
        result = invoke('history-reference', {'record_id': 'E-41-other', 'after_revision': 1}, 'operator', self.database)
        contains(self, result, {'history': []})

    def test_partition_filter_rejects_non_value(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-reference', {'brief': True}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')
        result = invoke('list-reference', {'brief': 'J-7', 'after': 'zzzz'}, 'viewer', self.database)
        contains(self, result, {'items': [], 'next': None})

    def test_query_cursor_rejects_boolean(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-reference', {'limit': True}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-reference', {'after': []}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')

