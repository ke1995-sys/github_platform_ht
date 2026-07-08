from django.test import SimpleTestCase

from apps.ui_automation.ai_execution_helpers import (
    determine_execution_outcome,
    finalize_planned_tasks,
    get_next_active_task,
)


class DetermineExecutionOutcomeTests(SimpleTestCase):
    def test_pending_tasks_without_tracking_use_history(self):
        planned = [
            {'id': 1, 'description': 'login', 'status': 'pending'},
            {'id': 2, 'description': 'send mail', 'status': 'pending'},
        ]
        self.assertEqual(determine_execution_outcome(planned, history=object()), 'passed')

    def test_pending_tasks_with_partial_tracking_still_failed(self):
        planned = [
            {'id': 1, 'description': 'login', 'status': 'completed'},
            {'id': 2, 'description': 'send mail', 'status': 'pending'},
        ]
        self.assertEqual(determine_execution_outcome(planned), 'failed')

    def test_all_completed_is_passed(self):
        planned = [
            {'id': 1, 'description': 'login', 'status': 'completed'},
            {'id': 2, 'description': 'send mail', 'status': 'completed'},
        ]
        self.assertEqual(determine_execution_outcome(planned), 'passed')

    def test_failed_task_is_failed(self):
        planned = [
            {'id': 1, 'description': 'login', 'status': 'failed'},
        ]
        self.assertEqual(determine_execution_outcome(planned), 'failed')

    def test_stopped_flag(self):
        self.assertEqual(determine_execution_outcome([], stopped=True), 'stopped')


class FinalizePlannedTasksTests(SimpleTestCase):
    def test_finalize_passed_marks_all_pending_completed(self):
        planned = [
            {'id': 1, 'description': 'login', 'status': 'completed'},
            {'id': 2, 'description': 'send mail', 'status': 'pending'},
        ]
        changed = finalize_planned_tasks(planned, outcome='passed')
        self.assertTrue(changed)
        self.assertEqual(planned[1]['status'], 'completed')

    def test_finalize_failed_marks_first_active_failed(self):
        planned = [
            {'id': 1, 'description': 'login', 'status': 'completed'},
            {'id': 2, 'description': 'send mail', 'status': 'pending'},
            {'id': 3, 'description': 'assert', 'status': 'pending'},
        ]
        changed = finalize_planned_tasks(planned, outcome='failed')
        self.assertTrue(changed)
        self.assertEqual(planned[1]['status'], 'failed')
        self.assertEqual(planned[2]['status'], 'pending')

    def test_get_next_active_task(self):
        planned = [
            {'id': 1, 'description': 'login', 'status': 'completed'},
            {'id': 2, 'description': 'send mail', 'status': 'pending'},
        ]
        self.assertEqual(get_next_active_task(planned)['id'], 2)
