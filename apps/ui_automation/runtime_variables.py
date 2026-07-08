"""
UI 自动化运行时变量池：步骤间 {{变量名}} 引用与步骤成功后存变量。
"""
from typing import Any, Dict, List, Optional

from apps.api_testing.execution_engine import (
    get_variable_value,
    normalize_runtime_variables,
    replace_variables,
    set_variable_value,
)
from apps.core.variable_resolver import VariableResolver

_resolver = VariableResolver()


def create_runtime_pool(initial: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """每次用例执行开始时创建独立变量池，执行结束自动丢弃。"""
    return normalize_runtime_variables(initial or {})


def resolve_step_text(text: Any, pool: Optional[Dict[str, Any]] = None) -> Any:
    """先替换 {{变量名}}，再解析 ${函数()}。"""
    if not isinstance(text, str) or not text:
        return text
    pool = pool or {}
    resolved = replace_variables(text, pool)
    return _resolver.resolve(resolved)


def record_step_output(
    *,
    action_type: str,
    resolved_input: str = '',
    get_text_result: Optional[str] = None,
) -> Dict[str, Any]:
    data: Dict[str, Any] = {}
    if action_type in ('fill', 'pasteText') and resolved_input:
        data['resolved_value'] = resolved_input
    if action_type == 'getText' and get_text_result is not None:
        data['result'] = get_text_result
    return data


def apply_step_output_variables(
    step_data: Dict[str, Any],
    step_result: Dict[str, Any],
    pool: Dict[str, Any],
) -> List[str]:
    """步骤成功后，按配置将本步输出写入变量池。失败步骤不写入。"""
    if not step_result.get('success'):
        return []

    saved: List[str] = []
    rules = step_data.get('output_variables') or []
    action_type = step_data.get('action_type', '')

    for rule in rules:
        if not rule or rule.get('enabled', True) is False:
            continue
        name = (rule.get('name') or '').strip()
        source = (rule.get('source') or 'input_value').strip()
        if not name:
            continue

        value = ''
        if source == 'input_value':
            value = step_result.get('resolved_value') or ''
            if not value and action_type in ('fill', 'pasteText'):
                value = resolve_step_text(step_data.get('input_value', ''), pool)
        elif source == 'get_text':
            value = step_result.get('result') or ''

        if value:
            set_variable_value(pool, name, value)
            saved.append(name)

    return saved


def format_pool_snapshot(pool: Dict[str, Any]) -> Dict[str, str]:
    return {key: get_variable_value(pool, key) for key in pool.keys()}
