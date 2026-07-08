"""视图层/执行器共用的步骤流程运行封装"""

import time
from typing import Any, Dict, List, Optional, Tuple, Callable

from .runtime_variables import create_runtime_pool, apply_step_output_variables


def _build_step_maps(steps_data: List[Dict[str, Any]]):
    step_count = len(steps_data)
    step_payloads = [item['payload'] for item in steps_data]
    step_info_map = {
        item['payload'].get('step_number', index + 1): item
        for index, item in enumerate(steps_data)
    }
    return step_count, step_payloads, step_info_map


def _persist_step_variables(engine, step_payload, success, result_item, execution_logs):
    if not success:
        return
    step_result = {'success': True, **(getattr(engine, 'last_step_result', None) or {})}
    saved = apply_step_output_variables(step_payload, step_result, engine.runtime_variables)
    if saved:
        result_item['saved_variables'] = saved
        execution_logs.append(f"  ✓ 已保存变量: {', '.join(saved)}")


def _collect_flow_results(
    flow_results: List[Dict[str, Any]],
    step_results: List[Dict[str, Any]],
    execution_logs: List[str],
    detailed_errors: List[Dict[str, Any]],
    step_info_map: Dict[int, Dict[str, Any]],
    step_count: int,
    action_choices_dict: Dict[str, str],
):
    for flow_item in flow_results:
        step_results.append(flow_item)
        if flow_item.get('skipped'):
            execution_logs.append(
                f"步骤 {flow_item.get('step_number')} 已跳过: {flow_item.get('skip_reason', '')}"
            )
            continue
        if not flow_item.get('success'):
            step_info = step_info_map.get(flow_item.get('step_number'), {})
            element_data = step_info.get('element_data')
            detailed_errors.append({
                'step_number': flow_item.get('step_number'),
                'action_type': action_choices_dict.get(flow_item.get('action_type'), flow_item.get('action_type')),
                'element': element_data['name'] if element_data else '未知元素',
                'message': f"步骤 {flow_item.get('step_number')}/{step_count} 执行失败",
                'details': flow_item.get('error') or '',
                'description': flow_item.get('description') or ''
            })


def run_selenium_steps_with_flow(
    steps_data: List[Dict[str, Any]],
    engine,
    execution_logs: List[str],
    step_results: List[Dict[str, Any]],
    screenshots: List[Dict[str, Any]],
    detailed_errors: List[Dict[str, Any]],
    action_choices_dict: Dict[str, str],
    initial_variables: Optional[Dict[str, Any]] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> Tuple[bool, Optional[str]]:
    from .condition_utils import evaluate_condition_selenium
    from .step_flow import run_step_flow

    step_count, step_payloads, step_info_map = _build_step_maps(steps_data)

    engine.runtime_variables = create_runtime_pool(initial=initial_variables)

    def refresh_page(timeout_ms):
        engine.driver.refresh()
        time.sleep(min((timeout_ms or 30000) / 1000, 5))

    def evaluate_condition(step_payload, previous_success):
        return evaluate_condition_selenium(engine.driver, step_payload, previous_success)

    def execute_step(step_payload, attempt):
        step_number = step_payload.get('step_number')
        step_info = step_info_map.get(step_number)
        if not step_info:
            return {
                'step_number': step_number,
                'success': False,
                'error': f'未找到步骤 {step_number} 的配置',
            }

        step = step_info['step']
        action_type = step_info['action_type']
        description = step_info['description']
        element_data = step_info['element_data']
        action_type_text = action_choices_dict.get(action_type, action_type)

        execution_logs.append(f"========== 开始执行步骤 {step_number}/{step_count} ==========")
        if attempt > 0:
            execution_logs.append(f"  ↻ 第 {attempt + 1} 次重试")
        execution_logs.append(f"  操作: {action_type_text}")
        if description:
            execution_logs.append(f"  说明: {description}")

        try:
            success, step_log, screenshot_base64 = engine.execute_step(step, element_data or {})
            execution_logs.append(f"  {step_log}")
            execution_logs.append("")

            result_item = {
                'step_number': step_number,
                'action_type': action_type,
                'description': description or '',
                'success': success,
                'error': None if success else step_log,
            }

            if not success and screenshot_base64:
                screenshots.append({
                    'url': screenshot_base64,
                    'description': f'步骤 {step_number} 失败截图: {description or action_type_text}',
                    'step_number': step_number,
                })
            elif action_type == 'screenshot' and success and screenshot_base64:
                screenshots.append({
                    'url': screenshot_base64,
                    'description': f'步骤 {step_number}: {description or "手动截图"}',
                    'step_number': step_number,
                })

            _persist_step_variables(engine, step_payload, success, result_item, execution_logs)
            return result_item
        except Exception as exc:
            return {
                'step_number': step_number,
                'action_type': action_type,
                'description': description or '',
                'success': False,
                'error': str(exc),
            }

    flow_results, case_success, case_error = run_step_flow(
        step_payloads,
        execute_step,
        evaluate_condition,
        refresh_page,
        should_stop=should_stop,
    )

    _collect_flow_results(
        flow_results, step_results, execution_logs, detailed_errors,
        step_info_map, step_count, action_choices_dict,
    )

    if case_success:
        execution_logs.append(f"========== 执行完成 ({step_count} 个步骤全部通过) ==========")
    return case_success, case_error


async def run_playwright_steps_with_flow(
    steps_data: List[Dict[str, Any]],
    engine,
    execution_logs: List[str],
    step_results: List[Dict[str, Any]],
    screenshots: List[Dict[str, Any]],
    detailed_errors: List[Dict[str, Any]],
    action_choices_dict: Dict[str, str],
    initial_variables: Optional[Dict[str, Any]] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> Tuple[bool, Optional[str]]:
    from .condition_utils import evaluate_condition_playwright_async
    from .step_flow import run_step_flow_async

    step_count, step_payloads, step_info_map = _build_step_maps(steps_data)

    engine.runtime_variables = create_runtime_pool(initial=initial_variables)

    async def refresh_page(timeout_ms):
        try:
            await engine.page.reload(timeout=timeout_ms, wait_until='domcontentloaded')
        except Exception:
            await engine.page.wait_for_load_state('domcontentloaded', timeout=5000)

    async def evaluate_condition(step_payload, previous_success):
        return await evaluate_condition_playwright_async(engine.page, step_payload, previous_success)

    async def execute_step(step_payload, attempt):
        step_number = step_payload.get('step_number')
        step_info = step_info_map.get(step_number)
        if not step_info:
            return {
                'step_number': step_number,
                'success': False,
                'error': f'未找到步骤 {step_number} 的配置',
            }

        step = step_info['step']
        action_type = step_info['action_type']
        description = step_info['description']
        element_data = step_info['element_data']
        action_type_text = action_choices_dict.get(action_type, action_type)

        execution_logs.append(f"========== 开始执行步骤 {step_number}/{step_count} ==========")
        if attempt > 0:
            execution_logs.append(f"  ↻ 第 {attempt + 1} 次重试")
        execution_logs.append(f"  操作: {action_type_text}")
        if description:
            execution_logs.append(f"  说明: {description}")

        try:
            success, step_log, screenshot_base64 = await engine.execute_step(step, element_data or {})
            execution_logs.append(f"  {step_log}")
            execution_logs.append("")

            result_item = {
                'step_number': step_number,
                'action_type': action_type,
                'description': description or '',
                'success': success,
                'error': None if success else step_log,
            }

            if not success and screenshot_base64:
                screenshots.append({
                    'url': screenshot_base64,
                    'description': f'步骤 {step_number} 失败截图: {description or action_type_text}',
                    'step_number': step_number,
                })
            elif action_type == 'screenshot' and success and screenshot_base64:
                screenshots.append({
                    'url': screenshot_base64,
                    'description': f'步骤 {step_number}: {description or "手动截图"}',
                    'step_number': step_number,
                })

            _persist_step_variables(engine, step_payload, success, result_item, execution_logs)
            return result_item
        except Exception as exc:
            return {
                'step_number': step_number,
                'action_type': action_type,
                'description': description or '',
                'success': False,
                'error': str(exc),
            }

    flow_results, case_success, case_error = await run_step_flow_async(
        step_payloads,
        execute_step,
        evaluate_condition,
        refresh_page,
        should_stop=should_stop,
    )

    _collect_flow_results(
        flow_results, step_results, execution_logs, detailed_errors,
        step_info_map, step_count, action_choices_dict,
    )

    if case_success:
        execution_logs.append(f"========== 执行完成 ({step_count} 个步骤全部通过) ==========")
    return case_success, case_error
