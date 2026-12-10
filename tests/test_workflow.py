from runtime.dispatch import invoke
from runtime.errors import BusinessError
from tests.support import ServiceCase, contains


class WorkflowTests(ServiceCase):
    def test_current_result_with_lineage(self):
        result = invoke('print-rock-reference', {'record_id': 'E-41'}, 'viewer', self.database)
        contains(self, result, {'source': {'core': 'C-19', 'interval': [905, 1605], 'overlap_percent': 100}})
        result = invoke('pixel-from-depth', {'record_id': 'L-90', 'depth': 1200}, 'viewer', self.database)
        contains(self, result, {'survey_revision': 1})
        result = invoke('core-continuity', {'record_id': 'C-19'}, 'viewer', self.database)
        contains(self, result, {'expected_recovered_cm': 630})
        result = invoke('bore-datum', {'record_id': 'BH-X2'}, 'viewer', self.database)
        contains(self, result, {'datum': 'kelly'})

    def test_source_transition_removes_dependent_result(self):
        result = invoke('print-rock-reference', {'record_id': 'E-41'}, 'viewer', self.database)
        contains(self, result, {'source': {'core': 'C-19', 'interval': [905, 1605], 'overlap_percent': 100}})
        result = invoke('isolate-bore', {'record_id': 'BH-X2', 'expected': 1}, 'admin', self.database)
        contains(self, result, {'revision': 2})
        with self.assertRaises(BusinessError) as rejected:
            invoke('print-rock-reference', {'record_id': 'E-41'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 409)
        self.assertEqual(rejected.exception.code, 'reference_stale')

    def test_permission_preserves_live_result(self):
        result = invoke('print-rock-reference', {'record_id': 'E-41'}, 'viewer', self.database)
        contains(self, result, {'source': {'core': 'C-19', 'interval': [905, 1605], 'overlap_percent': 100}})
        with self.assertRaises(BusinessError) as rejected:
            invoke('isolate-bore', {'record_id': 'BH-X2', 'expected': 1}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 403)
        self.assertEqual(rejected.exception.code, 'forbidden')
        result = invoke('print-rock-reference', {'record_id': 'E-41'}, 'viewer', self.database)
        contains(self, result, {'source': {'core': 'C-19', 'interval': [905, 1605], 'overlap_percent': 100}})
        result = invoke('pixel-from-depth', {'record_id': 'L-90', 'depth': 1200}, 'viewer', self.database)
        contains(self, result, {'survey_revision': 1})
        result = invoke('core-continuity', {'record_id': 'C-19'}, 'viewer', self.database)
        contains(self, result, {'expected_recovered_cm': 630})
        result = invoke('bore-datum', {'record_id': 'BH-X2'}, 'viewer', self.database)
        contains(self, result, {'datum': 'kelly'})

    def test_stale_update_leaves_result_and_versions(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('isolate-bore', {'record_id': 'BH-X2', 'expected': 99}, 'admin', self.database)
        self.assertEqual(rejected.exception.status, 409)
        self.assertEqual(rejected.exception.code, 'stale')
        result = invoke('print-rock-reference', {'record_id': 'E-41'}, 'viewer', self.database)
        contains(self, result, {'source': {'core': 'C-19', 'interval': [905, 1605], 'overlap_percent': 100}})
        result = invoke('pixel-from-depth', {'record_id': 'L-90', 'depth': 1200}, 'viewer', self.database)
        contains(self, result, {'survey_revision': 1})
        result = invoke('core-continuity', {'record_id': 'C-19'}, 'viewer', self.database)
        contains(self, result, {'expected_recovered_cm': 630})
        result = invoke('bore-datum', {'record_id': 'BH-X2'}, 'viewer', self.database)
        contains(self, result, {'datum': 'kelly'})

    def test_repeat_read_cannot_outlive_source(self):
        result = invoke('print-rock-reference', {'record_id': 'E-41'}, 'viewer', self.database)
        contains(self, result, {'source': {'core': 'C-19', 'interval': [905, 1605], 'overlap_percent': 100}})
        result = invoke('print-rock-reference', {'record_id': 'E-41'}, 'viewer', self.database)
        contains(self, result, {'source': {'core': 'C-19', 'interval': [905, 1605], 'overlap_percent': 100}})
        result = invoke('isolate-bore', {'record_id': 'BH-X2', 'expected': 1}, 'admin', self.database)
        contains(self, result, {'revision': 2})
        with self.assertRaises(BusinessError) as rejected:
            invoke('print-rock-reference', {'record_id': 'E-41'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 409)
        self.assertEqual(rejected.exception.code, 'reference_stale')
        with self.assertRaises(BusinessError) as rejected:
            invoke('print-rock-reference', {'record_id': 'E-41'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 409)
        self.assertEqual(rejected.exception.code, 'reference_stale')

    def test_unknown_endpoint_rejects_missing_record(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('print-rock-reference', {'record_id': 'missing'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 404)
        self.assertEqual(rejected.exception.code, 'not_found')

    def test_repeated_transition_must_match_current_revision(self):
        result = invoke('isolate-bore', {'record_id': 'BH-X2', 'expected': 1}, 'admin', self.database)
        contains(self, result, {'revision': 2})
        with self.assertRaises(BusinessError) as rejected:
            invoke('isolate-bore', {'record_id': 'BH-X2', 'expected': 1}, 'admin', self.database)
        self.assertEqual(rejected.exception.status, 409)
        self.assertEqual(rejected.exception.code, 'stale')
        with self.assertRaises(BusinessError) as rejected:
            invoke('print-rock-reference', {'record_id': 'E-41'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 409)
        self.assertEqual(rejected.exception.code, 'reference_stale')

    def test_bad_context_identifier_rejected(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('print-rock-reference', {'record_id': True}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')

