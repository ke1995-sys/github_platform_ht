from django.test import SimpleTestCase

from apps.test_data.data_source_service import fetch_data_rows, run_with_data_rows
from apps.test_data.models import ParameterDataSource


class DataSourceServiceTests(SimpleTestCase):
    def test_fetch_inline_json_rows(self):
        source = ParameterDataSource(
            source_type=ParameterDataSource.SOURCE_INLINE_JSON,
            inline_content='[{"username":"a"},{"username":"b"}]',
            max_rows=10,
        )
        rows = fetch_data_rows(source)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['username'], 'a')

    def test_run_with_data_rows(self):
        source = ParameterDataSource(
            source_type=ParameterDataSource.SOURCE_INLINE_JSON,
            inline_content='[{"k":1},{"k":2}]',
            max_rows=10,
        )
        seen = []

        def run_once(row, index, batch_id):
            seen.append((row, index, batch_id))
            return {'passed': True, 'success': True}

        summary = run_with_data_rows(source, fail_fast=True, run_once=run_once)
        self.assertTrue(summary['success'])
        self.assertEqual(summary['total_iterations'], 2)
        self.assertEqual(len(seen), 2)
