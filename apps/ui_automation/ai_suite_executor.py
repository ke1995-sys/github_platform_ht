"""AI 套件顺序执行，套件内共享变量池。"""
import copy
import logging
import threading
import uuid

from django.db import connection
from django.utils import timezone

from .ai_case_execution import execute_ai_case_record, safe_save_record
from .ai_execution_helpers import STOP_SIGNALS, SUITE_STOP_SIGNALS
from .models import AIExecutionRecord, AISuite
from apps.api_testing.execution_engine import set_variable_value
from .runtime_variables import create_runtime_pool

logger = logging.getLogger(__name__)


def _run_ai_suite_iteration(
    ai_suite: AISuite,
    user,
    pool,
    enable_gif: bool = False,
    batch_id: str = None,
    iteration_index: int = 0,
    data_row: dict = None,
) -> dict:
    suite_cases = list(ai_suite.suite_cases.select_related('ai_case').order_by('order'))
    if not suite_cases:
        return {
            'passed_count': 0,
            'failed_count': 0,
            'execution_ids': [],
            'status': 'failed',
            'batch_id': batch_id or '',
            'iteration_index': iteration_index,
            'data_row': data_row or {},
        }

    batch_id = batch_id or uuid.uuid4().hex
    passed_count = 0
    failed_count = 0
    execution_ids = []
    stopped = False

    ai_suite.execution_status = 'running'
    ai_suite.passed_count = 0
    ai_suite.failed_count = 0
    ai_suite.save(update_fields=['execution_status', 'passed_count', 'failed_count', 'updated_at'])

    SUITE_STOP_SIGNALS[ai_suite.id] = False

    def should_stop():
        return SUITE_STOP_SIGNALS.get(ai_suite.id, False)

    for index, suite_case in enumerate(suite_cases, start=1):
        if should_stop():
            stopped = True
            break

        ai_case = suite_case.ai_case
        log_prefix = f"[数据行 {iteration_index + 1}] " if data_row else ''
        execution_record = AIExecutionRecord.objects.create(
            project=ai_case.project or ai_suite.project,
            ai_case=ai_case,
            ai_suite=ai_suite,
            suite_execution_batch=batch_id,
            execution_source='suite',
            case_name=ai_case.name,
            task_description=ai_case.task_description,
            status='running',
            executed_by=user,
            logs=f"{log_prefix}[System] 套件「{ai_suite.name}」第 {index}/{len(suite_cases)} 个用例，开始执行...\n",
        )
        execution_ids.append(execution_record.id)
        STOP_SIGNALS[execution_record.id] = False

        def case_should_stop():
            return should_stop() or STOP_SIGNALS.get(execution_record.id, False)

        try:
            status = execute_ai_case_record(
                execution_record,
                task_description=ai_case.task_description,
                output_variables=ai_case.output_variables,
                runtime_pool=pool,
                enable_gif=enable_gif,
                case_name=ai_case.name,
                should_stop=case_should_stop,
            )
        finally:
            if execution_record.id in STOP_SIGNALS:
                del STOP_SIGNALS[execution_record.id]

        if status == 'stopped' or should_stop():
            stopped = True
            break
        if status == 'passed':
            passed_count += 1
        else:
            failed_count += 1

    if stopped:
        final_status = 'stopped'
    elif failed_count:
        final_status = 'failed'
    else:
        final_status = 'passed'

    ai_suite.execution_status = final_status
    ai_suite.passed_count = passed_count
    ai_suite.failed_count = failed_count
    ai_suite.save(update_fields=['execution_status', 'passed_count', 'failed_count', 'updated_at'])

    if ai_suite.id in SUITE_STOP_SIGNALS:
        del SUITE_STOP_SIGNALS[ai_suite.id]

    return {
        'batch_id': batch_id,
        'passed_count': passed_count,
        'failed_count': failed_count,
        'execution_ids': execution_ids,
        'status': final_status,
        'passed': final_status == 'passed',
        'success': final_status == 'passed',
        'iteration_index': iteration_index,
        'data_row': data_row or {},
    }


def run_ai_suite_sync(ai_suite: AISuite, user, enable_gif: bool = False, batch_id: str = None) -> dict:
    """顺序执行套件内所有 AI 用例，支持参数数据源按行循环。"""
    from apps.test_data.data_source_service import run_with_data_rows

    data_source = getattr(ai_suite, 'parameter_data_source', None)
    fail_fast = getattr(ai_suite, 'data_driven_fail_fast', False)

    if not data_source:
        pool = create_runtime_pool()
        return _run_ai_suite_iteration(ai_suite, user, pool, enable_gif=enable_gif, batch_id=batch_id)

    def run_once(row, iteration_index, iter_batch_id):
        pool = create_runtime_pool()
        for key, value in (row or {}).items():
            set_variable_value(pool, key, value)
        return _run_ai_suite_iteration(
            ai_suite,
            user,
            pool,
            enable_gif=enable_gif,
            batch_id=iter_batch_id,
            iteration_index=iteration_index,
            data_row=row,
        )

    summary = run_with_data_rows(
        data_source,
        fail_fast=fail_fast,
        run_once=run_once,
    )
    last = summary['iterations'][-1] if summary.get('iterations') else {}
    return {
        'data_driven': True,
        'batch_id': summary.get('batch_id'),
        'total_iterations': summary.get('total_iterations'),
        'executed_iterations': summary.get('executed_iterations'),
        'passed_iterations': summary.get('passed_iterations'),
        'failed_iterations': summary.get('failed_iterations'),
        'iterations': summary.get('iterations'),
        'passed_count': summary.get('passed_iterations', 0),
        'failed_count': summary.get('failed_iterations', 0),
        'execution_ids': last.get('execution_ids', []),
        'status': 'passed' if summary.get('success') else 'failed',
    }


def run_ai_suite_in_background(ai_suite: AISuite, user, enable_gif: bool = False) -> str:
    """后台线程执行套件，返回 batch_id 供前端跟踪。"""
    batch_id = uuid.uuid4().hex

    def worker():
        try:
            connection.close()
        except Exception:
            pass
        try:
            run_ai_suite_sync(ai_suite, user, enable_gif=enable_gif, batch_id=batch_id)
        except Exception as exc:
            logger.error("AI 套件执行失败: %s", exc, exc_info=True)
            ai_suite.execution_status = 'failed'
            ai_suite.save(update_fields=['execution_status', 'updated_at'])
            if ai_suite.id in SUITE_STOP_SIGNALS:
                del SUITE_STOP_SIGNALS[ai_suite.id]

    thread = threading.Thread(target=worker)
    thread.daemon = True
    thread.start()
    return batch_id
