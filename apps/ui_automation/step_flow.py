"""测试步骤条件判断与失败处理流程"""

from typing import Any, Callable, Dict, List, Optional, Tuple


CONDITION_ELEMENT_TYPES = {
    'element_exists',
    'element_not_exists',
    'element_visible',
    'element_not_visible',
}


def step_config_from_model(step) -> Dict[str, Any]:
    """从 TestCaseStep 模型或已有 dict 提取流程控制字段。"""
    if isinstance(step, dict):
        data = step
        condition_element = data.get('condition_element')
    else:
        data = {
            'step_number': step.step_number,
            'action_type': step.action_type,
            'condition_type': getattr(step, 'condition_type', 'always') or 'always',
            'condition_timeout': getattr(step, 'condition_timeout', 3000) or 3000,
            'on_failure': getattr(step, 'on_failure', 'stop') or 'stop',
            'retry_count': getattr(step, 'retry_count', 0) or 0,
            'retry_refresh': getattr(step, 'retry_refresh', False),
            'goto_step_number': getattr(step, 'goto_step_number', None),
        }
        condition_element = None
        if getattr(step, 'condition_element', None):
            elem = step.condition_element
            condition_element = {
                'id': elem.id,
                'name': elem.name,
                'locator_value': elem.locator_value,
                'locator_strategy': elem.locator_strategy.name if elem.locator_strategy else 'css',
            }

    config = {
        'step_number': data.get('step_number'),
        'action_type': data.get('action_type'),
        'condition_type': data.get('condition_type') or 'always',
        'condition_timeout': data.get('condition_timeout') or 3000,
        'on_failure': data.get('on_failure') or 'stop',
        'retry_count': data.get('retry_count') or 0,
        'retry_refresh': bool(data.get('retry_refresh')),
        'goto_step_number': data.get('goto_step_number'),
        'condition_element': condition_element or data.get('condition_element'),
    }
    return config


def merge_flow_config(step_data: Dict[str, Any]) -> Dict[str, Any]:
    """合并步骤 dict 中的流程控制字段。"""
    merged = dict(step_data)
    flow = step_config_from_model(step_data)
    merged.update(flow)
    return merged


def find_step_index(steps: List[Dict[str, Any]], step_number: Optional[int]) -> Optional[int]:
    if not step_number:
        return None
    for index, step in enumerate(steps):
        current_number = step.get('step_number') or (index + 1)
        if current_number == step_number:
            return index
    return None


def condition_requires_element(condition_type: str) -> bool:
    return condition_type in CONDITION_ELEMENT_TYPES


def evaluate_previous_condition(condition_type: str, previous_success: bool) -> Tuple[bool, str]:
    if condition_type == 'previous_success':
        return previous_success, '上一步成功' if previous_success else '上一步失败，跳过'
    if condition_type == 'previous_failed':
        return not previous_success, '上一步失败' if not previous_success else '上一步成功，跳过'
    return True, ''


def run_step_flow(
    steps: List[Dict[str, Any]],
    execute_step: Callable[[Dict[str, Any], int], Dict[str, Any]],
    evaluate_condition: Callable[[Dict[str, Any], bool], Tuple[bool, str]],
    refresh_page: Optional[Callable[[int], None]] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> Tuple[List[Dict[str, Any]], bool, Optional[str]]:
    """
    按顺序执行步骤，支持条件跳过、失败重试、跳转。

    Returns:
        (step_results, case_success, case_error)
    """
    results: List[Dict[str, Any]] = []
    previous_success = True
    index = 0
    case_success = True
    case_error = None

    while index < len(steps):
        if should_stop and should_stop():
            case_success = False
            case_error = '用户手动停止'
            break

        step = merge_flow_config(steps[index])
        step_number = step.get('step_number') or (index + 1)

        should_run, skip_reason = evaluate_condition(step, previous_success)
        if not should_run:
            results.append({
                'step_number': step_number,
                'action_type': step.get('action_type'),
                'description': step.get('description', ''),
                'success': True,
                'skipped': True,
                'skip_reason': skip_reason,
            })
            index += 1
            continue

        on_failure = step.get('on_failure') or 'stop'
        max_retries = step.get('retry_count') or 0 if on_failure == 'retry' else 0
        attempt = 0
        step_success = False
        last_result: Optional[Dict[str, Any]] = None

        while attempt <= max_retries:
            if attempt > 0 and step.get('retry_refresh') and refresh_page:
                refresh_page(step.get('wait_time') or 30000)

            last_result = execute_step(step, attempt)
            last_result.setdefault('step_number', step_number)
            last_result.setdefault('action_type', step.get('action_type'))
            last_result.setdefault('description', step.get('description', ''))

            if last_result.get('success'):
                step_success = True
                break

            if attempt >= max_retries:
                break
            attempt += 1
            if last_result is not None:
                last_result['retry_attempt'] = attempt

        if last_result is not None:
            if attempt > 0 and not step_success:
                last_result['retry_exhausted'] = True
            results.append(last_result)

        previous_success = step_success

        if step_success:
            index += 1
            continue

        case_success = False
        case_error = last_result.get('error') if last_result else f'步骤 {step_number} 执行失败'

        if on_failure == 'continue':
            index += 1
            continue

        if on_failure == 'goto_step':
            target_index = find_step_index(steps, step.get('goto_step_number'))
            if target_index is not None:
                index = target_index
                continue
            case_error = f'步骤 {step_number} 失败，跳转目标步骤 {step.get("goto_step_number")} 不存在'
            break

        break

    return results, case_success, case_error


async def run_step_flow_async(
    steps: List[Dict[str, Any]],
    execute_step: Callable[[Dict[str, Any], int], Any],
    evaluate_condition: Callable[[Dict[str, Any], bool], Any],
    refresh_page: Optional[Callable[[int], Any]] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> Tuple[List[Dict[str, Any]], bool, Optional[str]]:
    """异步版步骤流程执行。"""
    results: List[Dict[str, Any]] = []
    previous_success = True
    index = 0
    case_success = True
    case_error = None

    while index < len(steps):
        if should_stop and should_stop():
            case_success = False
            case_error = '用户手动停止'
            break

        step = merge_flow_config(steps[index])
        step_number = step.get('step_number') or (index + 1)

        should_run, skip_reason = await evaluate_condition(step, previous_success)
        if not should_run:
            results.append({
                'step_number': step_number,
                'action_type': step.get('action_type'),
                'description': step.get('description', ''),
                'success': True,
                'skipped': True,
                'skip_reason': skip_reason,
            })
            index += 1
            continue

        on_failure = step.get('on_failure') or 'stop'
        max_retries = step.get('retry_count') or 0 if on_failure == 'retry' else 0
        attempt = 0
        step_success = False
        last_result: Optional[Dict[str, Any]] = None

        while attempt <= max_retries:
            if attempt > 0 and step.get('retry_refresh') and refresh_page:
                await refresh_page(step.get('wait_time') or 30000)

            last_result = await execute_step(step, attempt)
            last_result.setdefault('step_number', step_number)
            last_result.setdefault('action_type', step.get('action_type'))
            last_result.setdefault('description', step.get('description', ''))

            if last_result.get('success'):
                step_success = True
                break

            if attempt >= max_retries:
                break
            attempt += 1
            if last_result is not None:
                last_result['retry_attempt'] = attempt

        if last_result is not None:
            if attempt > 0 and not step_success:
                last_result['retry_exhausted'] = True
            results.append(last_result)

        previous_success = step_success

        if step_success:
            index += 1
            continue

        case_success = False
        case_error = last_result.get('error') if last_result else f'步骤 {step_number} 执行失败'

        if on_failure == 'continue':
            index += 1
            continue

        if on_failure == 'goto_step':
            target_index = find_step_index(steps, step.get('goto_step_number'))
            if target_index is not None:
                index = target_index
                continue
            case_error = f'步骤 {step_number} 失败，跳转目标步骤 {step.get("goto_step_number")} 不存在'
            break

        break

    return results, case_success, case_error
