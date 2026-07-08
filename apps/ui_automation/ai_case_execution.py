"""AI 用例同步执行核心逻辑，供单用例与套件复用。"""
import logging
import os
from typing import Any, Callable, Dict, Optional

from asgiref.sync import sync_to_async
from django.db import DatabaseError, connection
from django.utils import timezone

from .ai_agent import run_full_process_sync
from .ai_variable_utils import (
    build_output_capture_hint,
    extract_ai_output_variables,
    prepare_ai_task_description,
    resolve_ai_task_description,
)
from .ai_execution_helpers import (
    STOP_SIGNALS,
    ACTIVE_TASK_STATUSES,
    TERMINAL_TASK_STATUSES,
    extract_step_info,
    update_planned_task_status,
    backfill_prior_pending_tasks,
    mark_first_active_task,
    finalize_planned_tasks,
    summarize_planned_tasks,
    append_execution_summary,
    is_infrastructure_failure,
    determine_execution_outcome,
    history_indicates_failure,
)

logger = logging.getLogger(__name__)


def safe_save_record(record, update_fields=None, max_retries=3) -> bool:
    for attempt in range(max_retries):
        try:
            record.save(update_fields=update_fields)
            return True
        except (DatabaseError, Exception) as exc:
            error_str = str(exc)
            if '2006' in error_str or 'MySQL server has gone away' in error_str or error_str == '0':
                if attempt < max_retries - 1:
                    logger.warning("数据库连接失败 (尝试 %s/%s): %s", attempt + 1, max_retries, exc)
                    try:
                        connection.close()
                    except Exception:
                        pass
                    import time
                    time.sleep(0.5)
                    continue
            logger.error("数据库保存失败: %s", exc)
            raise
    return False


def process_gif_recording(execution_record, history):
    """处理 GIF 录制文件。"""
    try:
        import shutil
        from django.conf import settings

        default_gif_path = os.path.join(os.getcwd(), 'agent_history.gif')
        if not os.path.exists(default_gif_path):
            return

        media_dir = os.path.join(settings.MEDIA_ROOT, 'ai_recording')
        os.makedirs(media_dir, exist_ok=True)

        safe_name = execution_record.case_name.replace('/', '_').replace('\\', '_')
        timestamp = timezone.now().strftime('%Y%m%d%H%M%S')
        new_filename = f'{safe_name}_{timestamp}.gif'
        dest_path = os.path.join(media_dir, new_filename)

        shutil.move(default_gif_path, dest_path)
        execution_record.gif_path = os.path.join('ai_recording', new_filename).replace('\\', '/')
    except Exception as exc:
        logger.warning("处理 GIF 录制失败: %s", exc)


def auto_mark_completed_tasks(execution_record, *, history=None, stopped: bool = False):
    """根据执行结果补齐子任务状态，供时间线与统计使用。"""
    if not execution_record.planned_tasks or stopped:
        return False

    if execution_record.status == 'passed':
        changed = finalize_planned_tasks(
            execution_record.planned_tasks,
            outcome='passed',
        )
    elif execution_record.status == 'failed':
        changed = finalize_planned_tasks(
            execution_record.planned_tasks,
            outcome='failed',
            history=history,
        )
    else:
        changed = False

    summary = summarize_planned_tasks(execution_record.planned_tasks)
    logger.info(
        "Task status summary: %s completed, %s pending, %s failed, %s skipped",
        summary['completed'], summary['pending'], summary['failed'], summary['skipped'],
    )
    return changed


def execute_ai_case_record(
    execution_record,
    *,
    task_description: str,
    output_variables=None,
    runtime_pool: Optional[Dict[str, Any]] = None,
    enable_gif: bool = False,
    case_name: Optional[str] = None,
    should_stop: Optional[Callable[[], bool]] = None,
    on_complete: Optional[Callable[[str], None]] = None,
) -> str:
    """
    同步执行一条 AI 执行记录，返回最终状态 passed/failed/stopped。
    """
    os.environ['DJANGO_ALLOW_ASYNC_UNSAFE'] = 'true'
    pool = runtime_pool if runtime_pool is not None else {}
    resolved_task, inline_saved, hint = prepare_ai_task_description(
        task_description,
        pool,
        output_variables or [],
    )
    final_task = resolved_task + hint if hint else resolved_task

    execution_record.resolved_task_description = final_task
    execution_record.task_description = task_description
    execution_record.extracted_variables = dict(inline_saved)
    if inline_saved:
        execution_record.logs = (
            (execution_record.logs or '')
            + f"\n[System] 已内联保存变量: {inline_saved}\n"
        )
    safe_save_record(
        execution_record,
        update_fields=['resolved_task_description', 'task_description', 'extracted_variables', 'logs'],
    )

    should_stop = should_stop or (lambda: False)

    try:
        async def on_analysis_complete(planned_tasks):
            execution_record.planned_tasks = planned_tasks
            execution_record.logs += "已解析执行步骤，开始执行...\n"
            await sync_to_async(safe_save_record)(execution_record, update_fields=['planned_tasks', 'logs'])

        async def on_step_update(step_info):
            try:
                if step_info.get('type') == 'log':
                    content = step_info.get('content')
                    if content:
                        execution_record.logs += content
                        await sync_to_async(safe_save_record)(execution_record, update_fields=['logs'])
                    return

                task_id = step_info.get('task_id')
                status = step_info.get('status')
                if task_id and status:
                    backfilled_ids = []
                    if str(status).strip().lower() == 'completed':
                        backfilled_ids = backfill_prior_pending_tasks(
                            execution_record.planned_tasks,
                            task_id,
                        )
                        if backfilled_ids:
                            execution_record.logs += (
                                f"\n[System] 已补齐遗漏标记的前序子任务: "
                                f"{', '.join(map(str, backfilled_ids))}"
                            )
                    updated = update_planned_task_status(
                        execution_record.planned_tasks,
                        task_id,
                        status,
                    )
                    if updated:
                        update_fields = ['planned_tasks']
                        if backfilled_ids:
                            update_fields.append('logs')
                        await sync_to_async(safe_save_record)(execution_record, update_fields=update_fields)
            except Exception as exc:
                logger.error("更新步骤状态失败: %s", exc)

        history = run_full_process_sync(
            final_task,
            analysis_callback=on_analysis_complete,
            step_callback=on_step_update,
            should_stop=should_stop,
            enable_gif=enable_gif,
            case_name=case_name,
        )

        stopped = should_stop()
        if stopped:
            execution_record.status = 'stopped'
            execution_record.logs += "\n[System] 任务已由用户停止。"
        else:
            if execution_record.planned_tasks:
                if history_indicates_failure(history):
                    finalize_planned_tasks(
                        execution_record.planned_tasks,
                        outcome='failed',
                        history=history,
                    )
                else:
                    finalize_planned_tasks(
                        execution_record.planned_tasks,
                        outcome='passed',
                    )

            execution_record.status = determine_execution_outcome(
                execution_record.planned_tasks,
                history,
            )
            execution_record.logs += (
                "\n执行完成，但检测到失败或未完成的子任务。" if execution_record.status == 'failed'
                else "\n执行完成。"
            )

        execution_record.end_time = timezone.now()
        execution_record.duration = (execution_record.end_time - execution_record.start_time).total_seconds()

        steps = []
        if history and hasattr(history, 'steps'):
            steps = [extract_step_info(step, index) for index, step in enumerate(history.steps)]
        execution_record.steps_completed = steps

        if execution_record.planned_tasks:
            auto_mark_completed_tasks(
                execution_record,
                history=history,
                stopped=stopped,
            )
            execution_record.logs = append_execution_summary(
                execution_record.logs,
                summarize_planned_tasks(execution_record.planned_tasks),
            )

        process_gif_recording(execution_record, history)

        if output_variables and execution_record.status == 'passed':
            extracted = extract_ai_output_variables(
                output_variables,
                execution_record,
                pool,
            )
            if extracted:
                execution_record.logs += f"\n[System] 已提取变量: {extracted}"

        safe_save_record(execution_record)
        if on_complete:
            on_complete(execution_record.status)
        return execution_record.status

    except Exception as exc:
        error_message = str(exc)
        failed_task_id = None if is_infrastructure_failure(error_message) else mark_first_active_task(
            execution_record.planned_tasks, 'failed'
        )
        execution_record.status = 'failed'
        execution_record.end_time = timezone.now()
        execution_record.duration = (execution_record.end_time - execution_record.start_time).total_seconds()
        if 'Execution LLM unavailable' in error_message:
            execution_record.logs += f"\n执行出错: AI 执行模型连接失败。{error_message}"
        else:
            execution_record.logs += f"\n执行出错: {error_message}"
        if failed_task_id is not None:
            execution_record.logs += f"\n[System] 子任务 {failed_task_id} 已自动标记为失败。"
        execution_record.logs = append_execution_summary(
            execution_record.logs,
            summarize_planned_tasks(execution_record.planned_tasks),
        )
        try:
            safe_save_record(execution_record)
        except Exception:
            logger.error("保存失败状态时出错", exc_info=True)
        if on_complete:
            on_complete('failed')
        return 'failed'


def run_ai_case_in_background(
    execution_record,
    *,
    task_description: str,
    output_variables=None,
    runtime_pool: Optional[Dict[str, Any]] = None,
    enable_gif: bool = False,
    case_name: Optional[str] = None,
    gif_processor=None,
):
    """在后台线程中执行 AI 用例。"""
    import threading

    def run_task():
        STOP_SIGNALS[execution_record.id] = False
        try:
            connection.close()
        except Exception:
            pass

        def should_stop():
            return STOP_SIGNALS.get(execution_record.id, False)

        execute_ai_case_record(
            execution_record,
            task_description=task_description,
            output_variables=output_variables,
            runtime_pool=runtime_pool,
            enable_gif=enable_gif,
            case_name=case_name,
            should_stop=should_stop,
        )

        if execution_record.id in STOP_SIGNALS:
            del STOP_SIGNALS[execution_record.id]

    thread = threading.Thread(target=run_task)
    thread.daemon = True
    thread.start()
