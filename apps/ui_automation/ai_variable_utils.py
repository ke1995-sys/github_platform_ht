"""AI 用例变量解析与输出提取。"""
import json
import re
from typing import Any, Dict, List, Optional, Tuple

from apps.api_testing.execution_engine import set_variable_value
from apps.ui_automation.runtime_variables import resolve_step_text


OUTPUT_MARKER_PATTERN = re.compile(r'\[OUTPUT:([^=\]]+)=([^\]]*)\]', re.IGNORECASE)
INLINE_SAVE_PATTERN = re.compile(r'\[保存为\s*(\w+)\]\s*', re.IGNORECASE)
INLINE_SAVE_BLOCK_PATTERN = re.compile(r'\{\{#(\w+)\}\}(.*?)\{\{/\1\}\}', re.DOTALL)
BRACE_ASSIGN_PATTERN = re.compile(r'(?<!\{)\{(\w+)\}\s*=\s*(.+)$')


def parse_declared_variable_names(task_description: str) -> List[str]:
    """从任务描述中解析内联声明的变量名。"""
    if not task_description:
        return []
    names = set()
    for match in INLINE_SAVE_PATTERN.finditer(task_description):
        if match.group(1):
            names.add(match.group(1).strip())
    for match in BRACE_ASSIGN_PATTERN.finditer(task_description):
        if match.group(1):
            names.add(match.group(1).strip())
    for match in INLINE_SAVE_BLOCK_PATTERN.finditer(task_description):
        if match.group(1):
            names.add(match.group(1).strip())
    return sorted(names)


def resolve_ai_task_description(task_description: str, pool: Optional[Dict[str, Any]] = None) -> str:
    """解析任务描述中的 {{变量名}} 与 ${函数()}。"""
    if not task_description:
        return ''
    return resolve_step_text(task_description, pool or {})


def process_inline_variable_saves(
    task_description: str,
    pool: Dict[str, Any],
) -> Tuple[str, Dict[str, str]]:
    """
    解析任务中的内联变量声明，写入变量池，并返回发给 AI 的清理后文本。

    支持：
    - [保存为 zt] 这是ai跟你交付的第一个邮件_${random_uuid(4, 1)}
    - {zt}=这是ai跟你交付的第一个邮件_${random_uuid(4, 1)}
    - {{#zt}}这是ai跟你交付的第一个邮件_${random_uuid(4, 1)}{{/zt}}
    """
    saved: Dict[str, str] = {}
    text = task_description or ''

    def replace_block(match: re.Match) -> str:
        name = (match.group(1) or '').strip()
        content = match.group(2) or ''
        resolved = resolve_step_text(content.strip(), pool)
        if name:
            set_variable_value(pool, name, resolved)
            saved[name] = str(resolved)
        return str(resolved)

    text = INLINE_SAVE_BLOCK_PATTERN.sub(replace_block, text)

    processed_lines: List[str] = []
    for line in text.splitlines():
        processed_lines.append(_process_inline_save_line(line, pool, saved))
    text = '\n'.join(processed_lines)

    return text, saved


def _process_inline_save_line(line: str, pool: Dict[str, Any], saved: Dict[str, str]) -> str:
    brace_match = BRACE_ASSIGN_PATTERN.search(line)
    if brace_match:
        name = (brace_match.group(1) or '').strip()
        raw_value = (brace_match.group(2) or '').strip()
        resolved = resolve_step_text(raw_value, pool) if raw_value else ''
        if name and resolved:
            set_variable_value(pool, name, str(resolved))
            saved[name] = str(resolved)
        return line[:brace_match.start()] + str(resolved)

    result = line
    while True:
        match = INLINE_SAVE_PATTERN.search(result)
        if not match:
            break
        name = (match.group(1) or '').strip()
        value_start = match.end()
        raw_value = result[value_start:].strip()
        resolved = resolve_step_text(raw_value, pool) if raw_value else ''
        if name and resolved:
            set_variable_value(pool, name, str(resolved))
            saved[name] = str(resolved)
        result = result[:match.start()] + str(resolved)
    return result


def prepare_ai_task_description(
    task_description: str,
    pool: Dict[str, Any],
    output_variables: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[str, Dict[str, str], str]:
    """
    准备 AI 执行任务文本：
    1. 处理内联保存变量
    2. 解析剩余 {{变量}} / ${函数()}
    3. 仅为未内联声明的变量追加 OUTPUT 采集提示
    """
    text, inline_saved = process_inline_variable_saves(task_description, pool)
    text = resolve_step_text(text, pool)

    remaining_rules = []
    for rule in output_variables or []:
        if not rule or rule.get('enabled', True) is False:
            continue
        name = (rule.get('name') or '').strip()
        if not name:
            continue
        source = (rule.get('source') or 'output_marker').strip()
        if name in inline_saved or source == 'inline_save':
            continue
        remaining_rules.append(rule)

    hint = build_output_capture_hint(remaining_rules)
    return text, inline_saved, hint


def build_output_capture_hint(output_variables: List[Dict[str, Any]]) -> str:
    """为配置了输出变量的用例追加采集提示。"""
    names = [
        (rule.get('name') or '').strip()
        for rule in (output_variables or [])
        if rule and rule.get('enabled', True) and (rule.get('name') or '').strip()
    ]
    if not names:
        return ''
    joined = '、'.join(names)
    return (
        f"\n\n[系统提示] 任务完成后，请将以下变量的值以 [OUTPUT:变量名=值] 格式写入日志末尾：{joined}。"
        "例如：[OUTPUT:orderId=12345]"
    )


def _collect_execution_text(execution_record) -> str:
    parts = [execution_record.logs or '']
    if execution_record.steps_completed:
        parts.append(json.dumps(execution_record.steps_completed, ensure_ascii=False))
    if execution_record.planned_tasks:
        parts.append(json.dumps(execution_record.planned_tasks, ensure_ascii=False))
    return '\n'.join(parts)


def _extract_by_regex(text: str, expression: str) -> str:
    if not expression:
        return ''
    match = re.search(expression, text, re.DOTALL | re.IGNORECASE)
    if not match:
        return ''
    if match.lastindex:
        return str(match.group(1)).strip()
    return str(match.group(0)).strip()


def _extract_by_keyword(text: str, keyword: str) -> str:
    if not keyword:
        return ''
    pattern = re.compile(re.escape(keyword) + r'\s*[:：]?\s*([^\n\r,，;；]+)', re.IGNORECASE)
    match = pattern.search(text)
    return match.group(1).strip() if match else ''


def _extract_last_step_text(steps_completed: List[Dict[str, Any]]) -> str:
    if not steps_completed:
        return ''
    last = steps_completed[-1] or {}
    for key in ('result', 'action', 'description', 'content', 'text'):
        value = last.get(key)
        if value:
            return str(value).strip()
    return json.dumps(last, ensure_ascii=False)


def extract_ai_output_variables(
    output_variables,
    execution_record,
    pool: Dict[str, Any],
) -> Dict[str, str]:
    """从 AI 执行结果中提取输出变量并写入变量池。"""
    extracted: Dict[str, str] = {}
    text_source = _collect_execution_text(execution_record)

    marker_values = {
        name.strip(): value.strip()
        for name, value in OUTPUT_MARKER_PATTERN.findall(text_source)
        if name.strip()
    }

    for rule in output_variables or []:
        if not rule or rule.get('enabled', True) is False:
            continue
        name = (rule.get('name') or '').strip()
        if not name:
            continue

        source = (rule.get('source') or 'output_marker').strip()
        value = ''

        if name in (execution_record.extracted_variables or {}):
            continue

        if source == 'inline_save':
            continue

        if source == 'output_marker' and name in marker_values:
            value = marker_values[name]
        elif source == 'regex':
            value = _extract_by_regex(text_source, rule.get('expression') or '')
        elif source == 'keyword':
            value = _extract_by_keyword(text_source, rule.get('keyword') or name)
        elif source == 'last_step':
            value = _extract_last_step_text(execution_record.steps_completed or [])

        if value:
            set_variable_value(pool, name, value)
            extracted[name] = value

    merged = dict(execution_record.extracted_variables or {})
    merged.update(extracted)
    execution_record.extracted_variables = merged
    return extracted
