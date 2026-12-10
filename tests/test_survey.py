from runtime.dispatch import invoke
from runtime.errors import BusinessError
from tests.support import ServiceCase, contains


class SurveyTests(ServiceCase):
    def test_source_record_saved(self):
        result = invoke('measure-tile', {'record_id': 'L-89-other', 'core': 'C-12', 'offset_cm': 10, 'residual': 5, 'tile_px': 1600, 'method': 'staff', 'status': 'analyzed'}, 'operator', self.database)
        contains(self, result, {'record_id': 'L-89-other', 'core': 'C-12', 'offset_cm': 10, 'residual': 5, 'tile_px': 1600, 'method': 'staff', 'status': 'analyzed'})

    def test_source_replay_is_idempotent(self):
        result = invoke('measure-tile', {'record_id': 'L-89-other', 'core': 'C-12', 'offset_cm': 10, 'residual': 5, 'tile_px': 1600, 'method': 'staff', 'status': 'analyzed'}, 'operator', self.database)
        contains(self, result, {'revision': 1})
        result = invoke('measure-tile', {'record_id': 'L-89-other', 'core': 'C-12', 'offset_cm': 10, 'residual': 5, 'tile_px': 1600, 'method': 'staff', 'status': 'analyzed'}, 'operator', self.database)
        contains(self, result, {'revision': 1})

    def test_invalid_source_value(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('measure-tile', {'record_id': False, 'core': 'C-12', 'offset_cm': 10, 'residual': 5, 'tile_px': 1600, 'method': 'staff', 'status': 'analyzed'}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')

    def test_source_write_requires_editor(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('measure-tile', {'record_id': 'L-89-other-denied', 'core': 'C-12', 'offset_cm': 10, 'residual': 5, 'tile_px': 1600, 'method': 'staff', 'status': 'analyzed'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 403)
        self.assertEqual(rejected.exception.code, 'forbidden')

    def test_excess_calibration_residual_denied(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('measure-tile', {'record_id': 'excess_calibration_residual_denied', 'core': 'C-12', 'offset_cm': 20, 'residual': 23, 'tile_px': 1600, 'method': 'staff', 'status': 'analyzed'}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'quality')

    def test_too_few_pixels_for_interval(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('measure-tile', {'record_id': 'too_few_pixels_for_interval', 'core': 'C-12', 'offset_cm': 20, 'residual': 3, 'tile_px': 700, 'method': 'staff', 'status': 'analyzed'}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'resolution')

    def test_unexamined_tile_cannot_enter_index(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('measure-tile', {'record_id': 'unexamined_tile_cannot_enter_index', 'core': 'C-12', 'offset_cm': 20, 'residual': 3, 'tile_px': 1600, 'method': 'staff', 'status': 'void'}, 'operator', self.database)
        self.assertEqual(rejected.exception.status, 422)
        self.assertEqual(rejected.exception.code, 'quality')

    def test_history_requires_write_role(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('history-survey', {'record_id': 'L-89-other'}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 403)
        self.assertEqual(rejected.exception.code, 'forbidden')

    def test_new_record_has_history(self):
        result = invoke('measure-tile', {'record_id': 'L-89-other', 'core': 'C-12', 'offset_cm': 10, 'residual': 5, 'tile_px': 1600, 'method': 'staff', 'status': 'analyzed'}, 'operator', self.database)
        contains(self, result, {'record_id': 'L-89-other', 'revision': 1})
        result = invoke('history-survey', {'record_id': 'L-89-other'}, 'operator', self.database)
        contains(self, result, {'revision': 1, 'next_revision': None, 'history': [{'revision': 1, 'snapshot': {'core': 'C-12', 'offset_cm': 10, 'residual': 5, 'tile_px': 1600, 'method': 'staff', 'status': 'analyzed'}}]})
        result = invoke('history-survey', {'record_id': 'L-89-other', 'after_revision': 1}, 'operator', self.database)
        contains(self, result, {'history': []})

    def test_partition_filter_rejects_non_value(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-survey', {'core': True}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')
        result = invoke('list-survey', {'core': 'C-12', 'after': 'zzzz'}, 'viewer', self.database)
        contains(self, result, {'items': [], 'next': None})

    def test_query_cursor_rejects_boolean(self):
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-survey', {'limit': True}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')
        with self.assertRaises(BusinessError) as rejected:
            invoke('list-survey', {'after': []}, 'viewer', self.database)
        self.assertEqual(rejected.exception.status, 400)
        self.assertEqual(rejected.exception.code, 'input')

