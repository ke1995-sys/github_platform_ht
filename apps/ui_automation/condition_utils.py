"""步骤执行条件：元素存在/可见等判断"""

from typing import Any, Dict, Optional, Tuple

from .step_flow import condition_requires_element, evaluate_previous_condition


def build_playwright_selector(element_data: Dict[str, Any]) -> str:
    locator_value = element_data['locator_value']
    locator_strategy = (element_data.get('locator_strategy') or 'css').lower()

    if locator_strategy in ['css', 'css selector']:
        return locator_value
    if locator_strategy == 'xpath':
        return f'xpath={locator_value}'
    if locator_strategy == 'id':
        return f'#{locator_value}'
    if locator_strategy == 'name':
        return f'[name="{locator_value}"]'
    if locator_strategy == 'text':
        return f'text={locator_value}'
    return locator_value


def evaluate_condition_playwright(page, step_config: Dict[str, Any], previous_success: bool) -> Tuple[bool, str]:
    condition_type = step_config.get('condition_type') or 'always'
    if condition_type == 'always':
        return True, ''

    if condition_type in ('previous_success', 'previous_failed'):
        return evaluate_previous_condition(condition_type, previous_success)

    if not condition_requires_element(condition_type):
        return True, ''

    element_data = step_config.get('condition_element')
    if not element_data:
        return False, '未配置条件元素，跳过步骤'

    timeout_ms = step_config.get('condition_timeout') or 3000
    selector = build_playwright_selector(element_data)
    locator = page.locator(selector)

    try:
        if condition_type == 'element_exists':
            locator.wait_for(state='attached', timeout=timeout_ms)
            return True, ''
        if condition_type == 'element_not_exists':
            locator.wait_for(state='attached', timeout=timeout_ms)
            return False, f'条件元素「{element_data.get("name", "")}」已存在，跳过步骤'
        if condition_type == 'element_visible':
            locator.wait_for(state='visible', timeout=timeout_ms)
            return True, ''
        if condition_type == 'element_not_visible':
            locator.wait_for(state='visible', timeout=timeout_ms)
            return False, f'条件元素「{element_data.get("name", "")}」已可见，跳过步骤'
    except Exception:
        if condition_type in ('element_not_exists', 'element_not_visible'):
            return True, ''
        element_name = element_data.get('name', '条件元素')
        return False, f'条件元素「{element_name}」未满足「{condition_type}」，跳过步骤'

    return True, ''


async def evaluate_condition_playwright_async(page, step_config: Dict[str, Any], previous_success: bool) -> Tuple[bool, str]:
    condition_type = step_config.get('condition_type') or 'always'
    if condition_type == 'always':
        return True, ''

    if condition_type in ('previous_success', 'previous_failed'):
        return evaluate_previous_condition(condition_type, previous_success)

    if not condition_requires_element(condition_type):
        return True, ''

    element_data = step_config.get('condition_element')
    if not element_data:
        return False, '未配置条件元素，跳过步骤'

    timeout_ms = step_config.get('condition_timeout') or 3000
    selector = build_playwright_selector(element_data)
    locator = page.locator(selector)

    try:
        if condition_type == 'element_exists':
            await locator.wait_for(state='attached', timeout=timeout_ms)
            return True, ''
        if condition_type == 'element_not_exists':
            await locator.wait_for(state='attached', timeout=timeout_ms)
            return False, f'条件元素「{element_data.get("name", "")}」已存在，跳过步骤'
        if condition_type == 'element_visible':
            await locator.wait_for(state='visible', timeout=timeout_ms)
            return True, ''
        if condition_type == 'element_not_visible':
            await locator.wait_for(state='visible', timeout=timeout_ms)
            return False, f'条件元素「{element_data.get("name", "")}」已可见，跳过步骤'
    except Exception:
        if condition_type in ('element_not_exists', 'element_not_visible'):
            return True, ''
        element_name = element_data.get('name', '条件元素')
        return False, f'条件元素「{element_name}」未满足「{condition_type}」，跳过步骤'

    return True, ''


def evaluate_condition_selenium(driver, step_config: Dict[str, Any], previous_success: bool) -> Tuple[bool, str]:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import WebDriverWait

    condition_type = step_config.get('condition_type') or 'always'
    if condition_type == 'always':
        return True, ''

    if condition_type in ('previous_success', 'previous_failed'):
        return evaluate_previous_condition(condition_type, previous_success)

    if not condition_requires_element(condition_type):
        return True, ''

    element_data = step_config.get('condition_element')
    if not element_data:
        return False, '未配置条件元素，跳过步骤'

    timeout_seconds = (step_config.get('condition_timeout') or 3000) / 1000
    locator_strategy = (element_data.get('locator_strategy') or 'css').lower()
    locator_value = element_data['locator_value']

    strategy_map = {
        'id': By.ID,
        'css': By.CSS_SELECTOR,
        'css selector': By.CSS_SELECTOR,
        'xpath': By.XPATH,
        'name': By.NAME,
        'class': By.CLASS_NAME,
        'tag': By.TAG_NAME,
    }
    by_type = strategy_map.get(locator_strategy, By.CSS_SELECTOR)
    wait = WebDriverWait(driver, timeout_seconds)

    try:
        if condition_type == 'element_exists':
            wait.until(EC.presence_of_element_located((by_type, locator_value)))
            return True, ''
        if condition_type == 'element_not_exists':
            wait.until(EC.presence_of_element_located((by_type, locator_value)))
            return False, f'条件元素「{element_data.get("name", "")}」已存在，跳过步骤'
        if condition_type == 'element_visible':
            wait.until(EC.visibility_of_element_located((by_type, locator_value)))
            return True, ''
        if condition_type == 'element_not_visible':
            wait.until(EC.visibility_of_element_located((by_type, locator_value)))
            return False, f'条件元素「{element_data.get("name", "")}」已可见，跳过步骤'
    except Exception:
        if condition_type in ('element_not_exists', 'element_not_visible'):
            return True, ''
        element_name = element_data.get('name', '条件元素')
        return False, f'条件元素「{element_name}」未满足「{condition_type}」，跳过步骤'

    return True, ''


def element_data_from_model(element) -> Optional[Dict[str, Any]]:
    if not element:
        return None
    return {
        'id': element.id,
        'name': element.name,
        'locator_value': element.locator_value,
        'locator_strategy': element.locator_strategy.name if element.locator_strategy else 'css',
        'wait_timeout': element.wait_timeout,
        'force_action': element.force_action,
    }


def build_steps_data_list(test_steps) -> list:
    """构建视图层/定时任务使用的步骤数据列表。"""
    steps_data = []
    for step in test_steps:
        payload = build_step_payload(step)
        steps_data.append({
            'step': step,
            'payload': payload,
            'action_type': step.action_type,
            'description': step.description,
            'element_data': payload.get('element'),
        })
    return steps_data


def build_step_payload(step) -> Dict[str, Any]:
    """构建完整步骤 payload，供执行器使用。"""
    payload = {
        'id': step.id,
        'step_number': step.step_number,
        'action_type': step.action_type,
        'description': step.description,
        'input_value': step.input_value,
        'wait_time': step.wait_time,
        'assert_type': step.assert_type,
        'assert_value': step.assert_value,
        'condition_type': getattr(step, 'condition_type', 'always') or 'always',
        'condition_timeout': getattr(step, 'condition_timeout', 3000) or 3000,
        'on_failure': getattr(step, 'on_failure', 'stop') or 'stop',
        'retry_count': getattr(step, 'retry_count', 0) or 0,
        'retry_refresh': getattr(step, 'retry_refresh', False),
        'goto_step_number': getattr(step, 'goto_step_number', None),
        'output_variables': getattr(step, 'output_variables', None) or [],
        'element': element_data_from_model(step.element),
        'condition_element': element_data_from_model(getattr(step, 'condition_element', None)),
    }
    return payload


def step_create_kwargs(test_case, index: int, step_data: Dict[str, Any]) -> Dict[str, Any]:
    """解析前端步骤数据为 TestCaseStep.objects.create 参数。"""
    data = dict(step_data)
    if 'element_id' in data:
        data['element'] = data.pop('element_id')
    if 'condition_element_id' in data:
        data['condition_element'] = data.pop('condition_element_id')

    for key in [
        'id', 'element_name', 'element_locator', 'created_at', 'expanded',
        'page_group_id', 'condition_page_group_id', 'test_case',
    ]:
        data.pop(key, None)

    element_id = data.get('element') or None
    condition_element_id = data.get('condition_element') or None

    return {
        'test_case': test_case,
        'step_number': data.get('step_number', index + 1),
        'action_type': data.get('action_type', 'click'),
        'element_id': element_id if element_id else None,
        'input_value': data.get('input_value', ''),
        'wait_time': data.get('wait_time', 1000),
        'assert_type': data.get('assert_type', ''),
        'assert_value': data.get('assert_value', ''),
        'description': data.get('description', ''),
        'condition_type': data.get('condition_type', 'always') or 'always',
        'condition_element_id': condition_element_id if condition_element_id else None,
        'condition_timeout': data.get('condition_timeout', 3000) or 3000,
        'on_failure': data.get('on_failure', 'stop') or 'stop',
        'retry_count': data.get('retry_count', 0) or 0,
        'retry_refresh': bool(data.get('retry_refresh')),
        'goto_step_number': data.get('goto_step_number') or None,
        'output_variables': data.get('output_variables') or [],
    }
