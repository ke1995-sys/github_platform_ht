"""AI 执行共享辅助函数。"""
import logging

logger = logging.getLogger(__name__)

STOP_SIGNALS = {}
SUITE_STOP_SIGNALS = {}

TERMINAL_TASK_STATUSES = {'completed', 'failed', 'skipped'}
ACTIVE_TASK_STATUSES = {'pending', 'in_progress'}


def extract_step_info(step, step_index):
    """提取步骤信息的辅助函数，确保返回可读的步骤描述。"""
    step_info = {'step': step_index}

    if hasattr(step, 'action'):
        action_data = step.action
        if isinstance(action_data, str):
            step_info['action'] = action_data
        elif hasattr(action_data, '__dict__'):
            attrs = {}
            for key in ['type', 'description', 'goal', 'coordinate', 'text', 'output', 'result']:
                if hasattr(action_data, key):
                    value = getattr(action_data, key)
                    if isinstance(value, str):
                        attrs[key] = value
                    elif callable(value):
                        attrs[key] = getattr(value, '__name__', str(value))
                    else:
                        attrs[key] = str(value)
            if attrs:
                step_info['action'] = attrs
        else:
            step_info['action'] = str(action_data)
    elif hasattr(step, 'model_output'):
        output_data = step.model_output
        if isinstance(output_data, str):
            step_info['action'] = output_data
        elif hasattr(output_data, '__dict__'):
            attrs = {'type': 'model_output'}
            for key in ['action', 'description', 'goal', 'coordinate', 'text']:
                if hasattr(output_data, key):
                    value = getattr(output_data, key)
                    attrs[key] = str(value) if value else None
            step_info['action'] = attrs
        else:
            step_info['action'] = str(output_data)
    elif hasattr(step, '__dict__'):
        attrs = {}
        for key in dir(step):
            if not key.startswith('_'):
                try:
                    value = getattr(step, key)
                    if not callable(value):
                        attrs[key] = str(value)
                except Exception:
                    pass
        if attrs:
            step_info['action'] = attrs
    else:
        if callable(step):
            step_info['action'] = f"<Action: {getattr(step, '__name__', 'unknown action')}>"
        else:
            step_info['action'] = str(step)

    return step_info


def update_planned_task_status(planned_tasks, task_id, task_status):
    if not planned_tasks or task_id is None or not task_status:
        return False

    normalized_status = str(task_status).strip().lower()
    for task in planned_tasks:
        if str(task.get('id')) == str(task_id):
            task['status'] = normalized_status
            return True
    return False


def backfill_prior_pending_tasks(planned_tasks, current_task_id):
    if not planned_tasks or current_task_id is None:
        return []

    try:
        current_task_id_int = int(current_task_id)
    except (TypeError, ValueError):
        return []

    task_by_id = {}
    for task in planned_tasks:
        try:
            task_by_id[int(task.get('id'))] = task
        except (TypeError, ValueError):
            continue

    current_task = task_by_id.get(current_task_id_int)
    previous_task = task_by_id.get(current_task_id_int - 1)
    if not current_task or not previous_task:
        return []

    if previous_task.get('status', 'pending') not in ACTIVE_TASK_STATUSES:
        return []

    previous_desc = str(previous_task.get('description', '')).strip()
    current_desc = str(current_task.get('description', '')).strip()

    verification_keywords = ['校验', '确认', '检查', '验证', '断言']
    if any(keyword in previous_desc for keyword in verification_keywords):
        return []

    dependency_pairs = [
        (['访问', '打开', '进入'], ['搜索', '输入', '点击', '查看']),
        (['搜索'], ['点击第', '点击第2条', '点击第二条', '查看详情']),
        (['点击第', '点击第2条', '点击第二条', '查看详情'], ['关闭', '关闭该标签页', '关闭标签页']),
        (['打开详情', '查看详情'], ['关闭', '返回']),
    ]

    def matches_any(text, keywords):
        return any(keyword in text for keyword in keywords)

    allowed = any(
        matches_any(previous_desc, prev_keywords) and matches_any(current_desc, curr_keywords)
        for prev_keywords, curr_keywords in dependency_pairs
    )

    if not allowed:
        return []

    previous_task['status'] = 'completed'
    return [current_task_id_int - 1]


def mark_first_active_task(planned_tasks, task_status):
    if not planned_tasks:
        return None

    normalized_status = str(task_status).strip().lower()
    for task in planned_tasks:
        if task.get('status', 'pending') in ACTIVE_TASK_STATUSES:
            task['status'] = normalized_status
            return task.get('id')
    return None


def get_next_active_task(planned_tasks):
    if not planned_tasks:
        return None

    for task in planned_tasks:
        if task.get('status', 'pending') in ACTIVE_TASK_STATUSES:
            return task
    return None


def finalize_planned_tasks(planned_tasks, *, outcome: str, history=None) -> bool:
    """根据最终执行结果补齐子任务状态。"""
    if not planned_tasks:
        return False

    changed = False
    normalized_outcome = str(outcome or '').strip().lower()

    if normalized_outcome == 'passed':
        for task in planned_tasks:
            if task.get('status', 'pending') in ACTIVE_TASK_STATUSES:
                task['status'] = 'completed'
                changed = True
        return changed

    if normalized_outcome == 'failed':
        if history_indicates_failure(history):
            failed_task_id = mark_first_active_task(planned_tasks, 'failed')
            return failed_task_id is not None
        for task in planned_tasks:
            if task.get('status', 'pending') in ACTIVE_TASK_STATUSES:
                task['status'] = 'failed'
                changed = True
                break
        return changed

    return False


def summarize_planned_tasks(planned_tasks):
    summary = {
        'total': 0,
        'completed': 0,
        'failed': 0,
        'skipped': 0,
        'pending': 0,
        'in_progress': 0,
    }
    if not planned_tasks:
        return summary

    summary['total'] = len(planned_tasks)
    for task in planned_tasks:
        task_status = task.get('status', 'pending')
        if task_status in summary:
            summary[task_status] += 1
        else:
            summary['pending'] += 1
    return summary


def append_execution_summary(logs, summary):
    if summary['total'] == 0:
        return logs
    return (
        f"{logs}\n[System] 子任务统计: 总数 {summary['total']}，"
        f"已完成 {summary['completed']}，失败 {summary['failed']}，"
        f"跳过 {summary['skipped']}，待处理 {summary['pending'] + summary['in_progress']}。"
    )


def history_indicates_failure(history) -> bool:
    """根据 browser-use 执行历史判断是否失败。"""
    if not history:
        return False
    try:
        if hasattr(history, 'is_successful'):
            success = history.is_successful()
            if success is not None:
                return not success
        if getattr(history, 'has_errors', None) is True:
            return True
        steps = history.steps if hasattr(history, 'steps') else []
        for step in steps:
            if getattr(step, 'status', None) == 'failed':
                return True
    except Exception:
        pass
    return False


def determine_execution_outcome(planned_tasks, history=None, *, stopped: bool = False) -> str:
    """根据子任务状态与执行历史判定最终状态。"""
    if stopped:
        return 'stopped'

    if planned_tasks:
        has_terminal_update = any(
            str(task.get('status', 'pending')).strip().lower() in TERMINAL_TASK_STATUSES
            for task in planned_tasks
        )
        if has_terminal_update:
            for task in planned_tasks:
                status = str(task.get('status', 'pending')).strip().lower()
                if status in ('failed', 'error'):
                    return 'failed'
                if status in ('pending', 'in_progress'):
                    return 'failed'
            return 'passed'

    if history_indicates_failure(history):
        return 'failed'
    return 'passed'


def is_infrastructure_failure(error_message: str) -> bool:
    message = (error_message or '').lower()
    infra_markers = [
        'execution llm unavailable',
        'connection error',
        'timed out',
        'timeout',
        'api key',
        'authentication',
        'unauthorized',
        'forbidden',
        'rate limit',
        'service unavailable',
    ]
    return any(marker in message for marker in infra_markers)
