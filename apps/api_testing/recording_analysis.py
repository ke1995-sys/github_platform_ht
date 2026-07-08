"""
录制流量 AI 分析管线：录制为事实 + AI 增强 + 平台 Schema 校验
"""
from __future__ import annotations

import copy
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

ALLOWED_ASSERTION_TYPES = frozenset({
    'status_code', 'response_time', 'contains', 'json_path', 'header', 'equals',
})

SENSITIVE_HEADER_KEYS = frozenset({
    'authorization', 'cookie', 'x-api-key', 'x-auth-token',
})

SENSITIVE_BODY_KEYS = frozenset({
    'pass', 'password', 'pwd', 'token', 'access_token', 'refresh_token', 'secret',
})

ENV_FIELD_ALIASES = {
    'user': 'username',
    'username': 'username',
    'pass': 'password',
    'password': 'password',
    'code': 'authCode',
}


def _truncate_text(text: str, limit: int = 4000) -> str:
    if not text:
        return ''
    return text if len(text) <= limit else text[:limit] + '...(truncated)'


def _parse_response_json(response_body: str) -> Optional[dict]:
    if not response_body:
        return None
    try:
        data = json.loads(response_body)
        return data if isinstance(data, dict) else None
    except (json.JSONDecodeError, TypeError):
        return None


def try_jsonpath(response_body: str, expression: str) -> Tuple[bool, Any, str]:
    expression = (expression or '').strip()
    if not expression:
        return False, None, 'JSONPath 为空'
    data = _parse_response_json(response_body)
    if data is None:
        return False, None, '响应不是有效 JSON'
    try:
        from jsonpath_ng import parse
        matches = parse(expression).find(data)
        if not matches:
            return False, None, f'路径无匹配: {expression}'
        return True, matches[0].value, ''
    except Exception as exc:
        return False, None, str(exc)


def redact_value(key: str, value: Any) -> Any:
    key_lower = (key or '').lower()
    if key_lower in SENSITIVE_BODY_KEYS:
        if isinstance(value, str) and len(value) > 8:
            return '***'
        return value
    if isinstance(value, dict):
        return {k: redact_value(k, v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_value(key, item) for item in value[:20]]
    return value


def redact_headers(headers: Any) -> List[dict]:
    result = []
    if not isinstance(headers, list):
        return result
    for item in headers:
        if not isinstance(item, dict):
            continue
        key = item.get('key') or item.get('name') or ''
        value = item.get('value', '')
        if key.lower() in SENSITIVE_HEADER_KEYS:
            value = '***'
        result.append({'key': key, 'value': value, 'enabled': item.get('enabled', True)})
    return result[:30]


def events_for_analysis_prompt(events: List[dict], limit: int = 40) -> List[dict]:
    """给 AI 的完整上下文（含 body/响应片段，敏感字段脱敏）。"""
    items = []
    for ev in events[:limit]:
        body = ev.get('body') or {}
        body_data = body.get('data') if isinstance(body, dict) else body
        if isinstance(body_data, dict):
            body_preview = redact_value('', copy.deepcopy(body_data))
        else:
            body_preview = _truncate_text(str(body_data or ''), 2000)

        items.append({
            'event_id': ev.get('id'),
            'order': ev.get('order'),
            'method': ev.get('method'),
            'url': (ev.get('url') or '')[:300],
            'path': urlparse(ev.get('url') or '').path[:160],
            'status_code': ev.get('status_code'),
            'request_headers': redact_headers(ev.get('headers')),
            'request_body': body_preview,
            'response_body_preview': _truncate_text(ev.get('response_body') or '', 4000),
        })
    return items


def parameterize_url(url: str, base_url: str = '') -> str:
    url = (url or '').strip()
    if not url:
        return url
    if '{{' in url:
        return url
    parsed = urlparse(url)
    if not parsed.scheme:
        return url
    origin = f'{parsed.scheme}://{parsed.netloc}'
    suffix = url[len(origin):]
    base = (base_url or '').strip().rstrip('/')
    if base and url.startswith(base):
        return '{{base_url}}' + url[len(base):]
    return '{{auth_url}}' + suffix


def parameterize_body_value(key: str, value: Any) -> Any:
    key_lower = (key or '').lower()
    env_key = ENV_FIELD_ALIASES.get(key_lower)
    if env_key and isinstance(value, (str, int, float, bool)):
        if key_lower in ('pass', 'password') and isinstance(value, str) and len(value) > 64:
            return '{{password}}'
        if env_key:
            return '{{' + env_key + '}}'
    if isinstance(value, dict):
        return {k: parameterize_body_value(k, v) for k, v in value.items()}
    if isinstance(value, list):
        return [parameterize_body_value(key, item) for item in value]
    return value


def parameterize_body(body: dict) -> dict:
    if not body or not isinstance(body, dict):
        return body or {}
    result = copy.deepcopy(body)
    body_type = result.get('type', 'json')
    data = result.get('data')
    if isinstance(data, dict):
        result['data'] = {k: parameterize_body_value(k, v) for k, v in data.items()}
    return result


def parameterize_headers(headers: List[dict]) -> List[dict]:
    result = []
    for item in headers or []:
        if not isinstance(item, dict) or not item.get('enabled', True):
            continue
        key = item.get('key') or ''
        value = str(item.get('value') or '')
        key_lower = key.lower()
        if key_lower == 'authorization' and value.lower().startswith('bearer '):
            value = 'Bearer {{accessToken}}'
        result.append({
            'key': key,
            'value': value,
            'enabled': True,
            'description': item.get('description', ''),
        })
    return result


def infer_extractors_from_event(ev: dict) -> List[dict]:
    """根据录制响应规则推断变量提取器。"""
    extractors: List[dict] = []
    response_body = ev.get('response_body') or ''
    url_lower = (ev.get('url') or '').lower()

    candidates = []
    if 'token' in url_lower or 'codefortoken' in url_lower:
        candidates.extend([
            ('accessToken', '$.data.value'),
            ('accessToken', '$.data.accessToken.value'),
            ('accessToken', '$.access'),
            ('authCode', '$.data.code'),
            ('authCode', '$.code'),
        ])
    if any(k in url_lower for k in ('login', 'auth')):
        candidates.extend([
            ('accessToken', '$.data.accessToken.value'),
            ('accessToken', '$.data.value'),
        ])
    if any(k in url_lower for k in ('mail', 'save', 'send', 'create', 'add')):
        candidates.extend([
            ('mailId', '$.data.taskId'),
            ('mailId', '$.data.id'),
            ('mailMessageId', '$.data.messageId'),
        ])
    if 'search' in url_lower or 'list' in url_lower:
        candidates.append(('searchResultId', '$.data.list[0].id'))
        candidates.append(('searchResultId', '$.data.results[0].id'))

    seen_names = set()
    for name, expr in candidates:
        if name in seen_names:
            continue
        ok, value, _ = try_jsonpath(response_body, expr)
        if ok and value is not None and isinstance(value, (str, int, float, bool)):
            extractors.append({
                'name': name,
                'type': 'json_path',
                'expression': expr,
                'enabled': True,
            })
            seen_names.add(name)
    return extractors


DYNAMIC_JSON_PATH_MARKERS = (
    'accesstoken', '.value', 'taskid', 'messageid', 'refreshtoken',
)


def _is_volatile_json_path(path: str) -> bool:
    """动态字段不做精确值断言（token/id 每次不同）。"""
    lower = (path or '').lower()
    return any(m in lower for m in DYNAMIC_JSON_PATH_MARKERS)


def infer_assertions_from_event(ev: dict) -> List[dict]:
    """根据录制响应生成平台合法断言（仅稳定字段，不写死 token/id）。"""
    assertions: List[dict] = [
        {
            'name': 'HTTP状态码',
            'type': 'status_code',
            'expected': ev.get('status_code') or 200,
        }
    ]
    response_body = ev.get('response_body') or ''
    data = _parse_response_json(response_body)
    if not data:
        return assertions

    code = data.get('code')
    if code is not None and str(code) in ('0', '200', 'success', 'Success'):
        assertions.append({
            'name': '业务code成功',
            'type': 'json_path',
            'json_path': '$.code',
            'expected': str(code),
        })

    return assertions


def step_from_event(ev: dict, base_url: str = '', name: str = '') -> dict:
    """从录制事件生成步骤（保留真实 body/header，做参数化）。"""
    url = ev.get('url') or ''
    headers = parameterize_headers(ev.get('headers') or [])
    body = parameterize_body(ev.get('body') or {})
    extractors = infer_extractors_from_event(ev)
    assertions = infer_assertions_from_event(ev)

    return {
        'event_id': ev.get('id'),
        'name': name or _default_step_name(ev.get('method', 'GET'), url),
        'method': ev.get('method', 'GET'),
        'url': parameterize_url(url, base_url),
        'headers': headers,
        'params': ev.get('params') or {},
        'body': body,
        'variable_extractors': extractors,
        'assertions': assertions,
        'description': ev.get('summary') or f'录制事件 #{ev.get("id")}，路径 {urlparse(url).path}',
    }


def _default_step_name(method: str, url: str) -> str:
    path = urlparse(url).path.rstrip('/')
    segment = path.split('/')[-1] if path else 'root'
    return f'{method} {segment}'


def build_steps_from_events(events: List[dict], base_url: str = '') -> List[dict]:
    return [step_from_event(ev, base_url) for ev in events]


def normalize_extractors(
    extractors: List[dict],
    response_body: str,
) -> Tuple[List[dict], List[str]]:
    warnings: List[str] = []
    normalized: List[dict] = []
    for item in extractors or []:
        if not item or item.get('enabled') is False:
            continue
        name = (item.get('name') or '').strip()
        expr = (item.get('expression') or item.get('json_path') or '').strip()
        if not name or not expr:
            continue
        ok, value, _ = try_jsonpath(response_body, expr)
        if not ok:
            warnings.append(f'变量提取「{name}」路径 {expr} 在录制响应中未命中，已跳过')
            continue
        if not isinstance(value, (str, int, float, bool)):
            warnings.append(f'变量提取「{name}」路径 {expr} 命中非标量值，已跳过')
            continue
        normalized.append({
            'name': name,
            'type': item.get('type', 'json_path'),
            'expression': expr,
            'enabled': True,
        })
    return normalized, warnings


def normalize_assertions(
    assertions: List[dict],
    response_body: str,
) -> Tuple[List[dict], List[str]]:
    warnings: List[str] = []
    normalized: List[dict] = []

    for item in assertions or []:
        if not item:
            continue
        atype = (item.get('type') or '').strip()
        name = (item.get('name') or '断言').strip()

        if atype == 'json_path_exists':
            path = (item.get('expected') or item.get('json_path') or '').strip()
            ok, value, _ = try_jsonpath(response_body, path)
            if ok:
                normalized.append({
                    'name': name,
                    'type': 'json_path',
                    'json_path': path,
                    'expected': str(value),
                })
                warnings.append(f'断言「{name}」从不支持的 json_path_exists 转为 json_path')
            else:
                warnings.append(f'断言「{name}」路径 {path} 无效，已移除')
            continue

        if atype == 'json_path_value':
            path = (item.get('expected') or item.get('json_path') or '').strip()
            expected = item.get('value', item.get('expected_value', ''))
            if path:
                normalized.append({
                    'name': name,
                    'type': 'json_path',
                    'json_path': path,
                    'expected': str(expected),
                })
                warnings.append(f'断言「{name}」从不支持的 json_path_value 转为 json_path')
            continue

        if atype not in ALLOWED_ASSERTION_TYPES:
            warnings.append(f'不支持的断言类型「{atype}」，已移除: {name}')
            continue

        if atype == 'json_path':
            path = (item.get('json_path') or item.get('expected') or '').strip()
            expected = item.get('expected_value', item.get('expected'))
            if path and path.startswith('$.'):
                if _is_volatile_json_path(path):
                    warnings.append(f'断言「{name}」路径 {path} 为动态字段，已跳过精确值断言（请用变量提取）')
                    continue
                ok, value, _ = try_jsonpath(response_body, path)
                if not ok:
                    warnings.append(f'断言「{name}」JSONPath {path} 在录制响应中未命中，已跳过')
                    continue
                if expected is None or expected == path:
                    expected = value
                normalized.append({
                    'name': name,
                    'type': 'json_path',
                    'json_path': path,
                    'expected': str(expected),
                })
            continue

        if atype == 'status_code':
            normalized.append({
                'name': name,
                'type': 'status_code',
                'expected': int(item.get('expected', 200)),
            })
        elif atype == 'contains':
            normalized.append({
                'name': name,
                'type': 'contains',
                'expected': str(item.get('expected', '')),
            })
        elif atype == 'header':
            normalized.append({
                'name': name,
                'type': 'header',
                'header_name': item.get('header_name', ''),
                'expected_value': item.get('expected_value', item.get('expected', '')),
            })
        elif atype == 'equals':
            normalized.append({
                'name': name,
                'type': 'equals',
                'expected': str(item.get('expected', '')),
            })
        elif atype == 'response_time':
            normalized.append({
                'name': name,
                'type': 'response_time',
                'expected': item.get('expected', 3000),
            })

    return normalized, warnings


def apply_dynamic_subject_parameterization(step: dict, ev: Optional[dict] = None) -> Tuple[dict, List[str]]:
    """发件主题参数化：使用动态函数；搜索步骤应配合主题前缀匹配。"""
    warnings: List[str] = []
    url_lower = (step.get('url') or '').lower()
    body = step.get('body') or {}
    data = body.get('data') if isinstance(body, dict) else None

    if isinstance(data, dict):
        is_mail_send = any(k in url_lower for k in ('mailsave', 'mailssave', 'sendmail', '/mail/save', '/mail/send'))
        if is_mail_send and 'search' not in url_lower:
            if isinstance(data.get('subject'), str) and '{{' not in data['subject'] and '${' not in data['subject']:
                data['subject'] = '接口自动化_${timestamp()}'
                warnings.append('发件 subject 已参数化为 接口自动化_${timestamp()}；搜索步骤将用主题前缀匹配')
            send_mail = data.get('sendMailInfo')
            if isinstance(send_mail, dict) and isinstance(send_mail.get('subject'), str):
                if '{{' not in send_mail['subject'] and '${' not in send_mail['subject']:
                    send_mail['subject'] = '接口自动化_${timestamp()}'
        step['body'] = body

    if 'search' in url_lower:
        params = step.get('params') or {}
        if isinstance(params, dict) and 'subject' in params:
            params['subject'] = '接口自动化'
            step['params'] = params
            warnings.append('搜索 subject 已改为主题前缀「接口自动化」，与动态发件主题配合')
        url = step.get('url') or ''
        if 'subject=' in url.lower():
            step['url'] = re.sub(r'subject=[^&]*', 'subject=接口自动化', url, count=1, flags=re.IGNORECASE)

    return step, warnings


def normalize_step(step: dict, ev: Optional[dict] = None) -> Tuple[dict, List[str]]:
    """校验并规范化单步。"""
    warnings: List[str] = []
    response_body = (ev or {}).get('response_body') or ''

    extractors, w1 = normalize_extractors(step.get('variable_extractors') or [], response_body)
    assertions, w2 = normalize_assertions(step.get('assertions') or [], response_body)
    warnings.extend(w1)
    warnings.extend(w2)

    if not extractors and ev:
        extractors = infer_extractors_from_event(ev)
    if not assertions and ev:
        assertions = infer_assertions_from_event(ev)

    result = copy.deepcopy(step)
    result['variable_extractors'] = extractors
    result['assertions'] = assertions
    return result, warnings


    return step, warnings


def assess_recording_quality(events: List[dict]) -> List[str]:
    """分析前录制质量检查。"""
    issues: List[str] = []
    for ev in events:
        eid = ev.get('id')
        label = f'事件#{eid}' if eid is not None else '某步骤'
        status = ev.get('status_code')
        if status and int(status) >= 400:
            issues.append(f'{label} HTTP {status}，录制时可能已失败')
        data = _parse_response_json(ev.get('response_body') or '')
        if data is not None and data.get('code') is not None:
            code = str(data.get('code'))
            if code not in ('0', '200', 'success', 'Success'):
                issues.append(f'{label} 业务 code={code}，非成功响应')
    return issues


def build_rule_skeleton_summary(steps: List[dict]) -> List[dict]:
    """告诉 AI 规则引擎已生成的骨架，请专补缺口。"""
    summary = []
    for step in steps:
        ext_names = [e.get('name') for e in (step.get('variable_extractors') or []) if e.get('name')]
        vars_in_step = re.findall(r'\{\{(\w+)\}\}', json.dumps(step.get('headers') or []))
        vars_in_step += re.findall(r'\{\{(\w+)\}\}', json.dumps(step.get('body') or {}))
        vars_in_step += re.findall(r'\{\{(\w+)\}\}', step.get('url') or '')
        summary.append({
            'event_id': step.get('event_id'),
            'name': step.get('name'),
            'method': step.get('method'),
            'url': (step.get('url') or '')[:160],
            'rule_extractors': ext_names,
            'rule_variables_used': sorted(set(vars_in_step)),
        })
    return summary


def _apply_url_query_param(url: str, key: str, value: str) -> str:
    if not url or not key:
        return url
    if f'{key}=' in url:
        return re.sub(rf'({re.escape(key)}=)[^&]*', rf'\g<1>{value}', url, count=1, flags=re.IGNORECASE)
    sep = '&' if '?' in url else '?'
    return f'{url}{sep}{key}={value}'


def _coerce_binding_value(value: str) -> Any:
    text = str(value)
    if text.startswith('{{') and text.endswith('}}'):
        return text
    if text.startswith('${') and text.endswith('}'):
        return text
    if text.isdigit():
        return int(text)
    return text


def apply_target_value(step: dict, target: str, value: str) -> bool:
    """按路径写回步骤字段。target: header.X / body.data.x / params.x / url.query.x"""
    target = (target or '').strip()
    value = str(value) if value is not None else ''
    if not target or not value:
        return False

    if target.startswith('header.'):
        header_key = target.split('.', 1)[1]
        headers = list(step.get('headers') or [])
        found = False
        for item in headers:
            if isinstance(item, dict) and (item.get('key') or '').lower() == header_key.lower():
                item['value'] = value
                found = True
                break
        if not found:
            headers.append({'key': header_key, 'value': value, 'enabled': True, 'description': ''})
        step['headers'] = headers
        return True

    if target.startswith('body.'):
        parts = target.split('.')[1:]
        body = step.setdefault('body', {'type': 'json', 'data': {}})
        if not parts or parts[0] != 'data':
            return False
        data = body.setdefault('data', {})
        if len(parts) == 2:
            data[parts[1]] = _coerce_binding_value(value)
            return True
        cur = data
        for part in parts[1:-1]:
            if not isinstance(cur.get(part), dict):
                cur[part] = {}
            cur = cur[part]
        cur[parts[-1]] = _coerce_binding_value(value)
        return True

    if target.startswith('params.'):
        param_key = target.split('.', 1)[1]
        params = step.setdefault('params', {})
        if isinstance(params, dict):
            params[param_key] = _coerce_binding_value(value)
            return True
        return False

    if target.startswith('url.query.'):
        param_key = target.split('.', 2)[2]
        step['url'] = _apply_url_query_param(step.get('url') or '', param_key, value)
        return True

    return False


def apply_ai_field_changes(step: dict, enrichment: dict) -> Tuple[List[str], List[str]]:
    applied: List[str] = []
    skipped: List[str] = []

    for item in enrichment.get('parameterize') or enrichment.get('parameterize_fields') or []:
        if not isinstance(item, dict):
            continue
        target = (item.get('target') or item.get('field') or '').strip()
        value = item.get('value')
        if value is None:
            value = item.get('variable')
            if value and not str(value).startswith('{{'):
                value = '{{' + str(value).strip('{} ') + '}}'
        if apply_target_value(step, target, str(value)):
            applied.append(f'{target} → {value}')
        elif target:
            skipped.append(f'未能应用参数化 {target}')

    for item in enrichment.get('field_bindings') or []:
        if not isinstance(item, dict):
            continue
        target = (item.get('target') or item.get('field') or '').strip()
        value = item.get('value')
        if value is None and item.get('variable'):
            var = str(item.get('variable')).strip('{} ')
            value = '{{' + var + '}}'
        if apply_target_value(step, target, str(value)):
            reason = item.get('reason') or item.get('from_extractor') or ''
            applied.append(f'{target} → {value}' + (f' ({reason})' if reason else ''))
        elif target:
            skipped.append(f'未能应用绑定 {target}')

    return applied, skipped


def merge_extractor_lists(
    base_extractors: List[dict],
    ai_extractors: List[dict],
    response_body: str,
) -> Tuple[List[dict], List[str]]:
    warnings: List[str] = []
    normalized_ai, w = normalize_extractors(ai_extractors, response_body)
    warnings.extend(w)
    by_name: Dict[str, dict] = {}
    for item in base_extractors or []:
        name = (item.get('name') or '').strip()
        if name:
            by_name[name] = item
    for item in normalized_ai:
        by_name[item['name']] = item
    return list(by_name.values()), warnings


def build_step_insight(step: dict, enrichment: dict, applied: List[str], skipped: List[str]) -> dict:
    links = []
    for item in enrichment.get('field_bindings') or []:
        if not isinstance(item, dict):
            continue
        links.append({
            'target': item.get('target') or item.get('field'),
            'variable': item.get('variable') or item.get('value'),
            'from_event_id': item.get('from_step_event_id') or item.get('from_event_id'),
            'from_extractor': item.get('from_extractor'),
            'reason': item.get('reason', ''),
        })
    return {
        'description': enrichment.get('description') or step.get('description', ''),
        'extractors': step.get('variable_extractors') or [],
        'assertions_count': len(step.get('assertions') or []),
        'bindings_applied': applied,
        'bindings_skipped': skipped,
        'upstream_links': links,
        'uses_variables': sorted(set(re.findall(
            r'\{\{(\w+)\}\}',
            json.dumps({
                'headers': step.get('headers'),
                'body': step.get('body'),
                'url': step.get('url'),
                'params': step.get('params'),
            }),
        ))),
    }


def merge_ai_enrichment(
    base_step: dict,
    enrichment: dict,
    ev: dict,
) -> Tuple[dict, List[str], dict]:
    warnings: List[str] = []
    step = copy.deepcopy(base_step)

    if enrichment.get('name'):
        step['name'] = enrichment['name']
    if enrichment.get('description'):
        step['description'] = enrichment['description']

    applied, skipped = apply_ai_field_changes(step, enrichment)
    if applied:
        warnings.append(f'步骤「{step.get("name")}」已应用 AI 字段建议: {"; ".join(applied[:4])}')
    for s in skipped[:3]:
        warnings.append(f'步骤「{step.get("name")}」: {s}')

    base_ext = step.get('variable_extractors') or []
    if enrichment.get('variable_extractors'):
        merged_ext, w = merge_extractor_lists(
            base_ext,
            enrichment['variable_extractors'],
            ev.get('response_body') or '',
        )
        warnings.extend(w)
        step['variable_extractors'] = merged_ext

    if enrichment.get('assertions'):
        merged_asr, w = normalize_assertions(
            enrichment['assertions'],
            ev.get('response_body') or '',
        )
        warnings.extend(w)
        existing = step.get('assertions') or []
        step['assertions'] = merged_asr or existing

    step, w = normalize_step(step, ev)
    warnings.extend(w)
    insight = build_step_insight(step, enrichment, applied, skipped)
    step['ai_insight'] = insight
    return step, warnings, insight


def build_ai_enrichment_prompt(
    events: List[dict],
    intent_description: str = '',
    scope_note: str = '',
    rule_skeleton: Optional[List[dict]] = None,
    quality_issues: Optional[List[str]] = None,
) -> str:
    prompt_events = events_for_analysis_prompt(events, limit=40)
    assertion_schema = """
断言 assertions 只允许以下 type（禁止 json_path_exists、json_path_value 等自创类型）：
- status_code: {"name":"...","type":"status_code","expected":200}
- json_path: {"name":"...","type":"json_path","json_path":"$.code","expected":"0"}
- contains / header / equals / response_time 同上平台支持类型

变量提取 variable_extractors：
- {"name":"变量名","type":"json_path","expression":"$.path","enabled":true}

字段路径 target 格式：
- header.Authorization
- body.data.字段名 或 body.data.sendMailInfo.subject
- params.字段名
- url.query.字段名
"""
    skeleton_text = ''
    if rule_skeleton:
        skeleton_text = f'\n平台规则已生成骨架（请专补缺口，勿重复已完成项）：\n{json.dumps(rule_skeleton, ensure_ascii=False)[:6000]}'
    quality_text = ''
    if quality_issues:
        quality_text = f'\n录制质量问题（请在 quality_issues 中复述并补充）：\n{json.dumps(quality_issues, ensure_ascii=False)}'

    return f"""你是 API 测试专家。用户已录制完整 HTTP 流量（含请求与响应）。
平台已用规则生成初步步骤，你的任务是：基于录制事实做跨步骤推理，并给出可落地的字段级建议。

{scope_note}
{intent_description and '用户关注的业务流程：' + intent_description or ''}
{skeleton_text}
{quality_text}

{assertion_schema}

你必须：
1. 对比各步 request/response，推断步骤间依赖（token、业务 id、列表查询条件等）
2. 为每步给出 variable_extractors（JSONPath 必须在对应 response_body_preview 中可验证）
3. 用 field_bindings 说明本步哪些字段应引用上游变量（写 target + value 如 {{{{accessToken}}}}）
4. 用 parameterize 说明应改为环境变量或动态值的字段（如 user→{{{{username}}}}, pass→{{{{password}}}}, subject→接口自动化_${{timestamp()}}）
5. 找出仍写死在 body/header 但明显来自上一步响应的字段，务必给出 field_bindings
6. 不断言 token/id 的具体值；业务 code 成功可断言
7. password/pass 可用 {{{{password}}}}（预存密文）或 ${{rsa_encrypt({{{{plain_password}}}}, {{{{rsa_public_key}}}})}}（运行时加密，公钥放环境变量 rsa_public_key）

只返回 JSON：
{{
  "quality_issues": ["..."],
  "step_links": [
    {{"from_event_id": 1, "to_event_id": 2, "variable": "accessToken", "used_in": "header.Authorization"}}
  ],
  "enrichments": [
    {{
      "event_id": 123,
      "name": "步骤中文名",
      "description": "本步在流程中的作用",
      "variable_extractors": [...],
      "assertions": [...],
      "field_bindings": [
        {{"target": "header.Authorization", "value": "Bearer {{{{accessToken}}}}", "from_event_id": 100, "from_extractor": "accessToken", "reason": "登录 token"}}
      ],
      "parameterize": [
        {{"target": "body.data.user", "value": "{{{{username}}}}", "reason": "登录账号"}}
      ]
    }}
  ],
  "dependencies": ["步骤2 Authorization 使用步骤1 的 accessToken"],
  "suggestions": ["..."]
}}

录制流量（含 request_body 与 response_body_preview）：
{json.dumps(prompt_events, ensure_ascii=False)[:24000]}"""


def _event_needs_mail_tuning(ev: dict) -> bool:
    url = (ev.get('url') or '').lower()
    return any(k in url for k in ('mail', 'send', 'search', 'mailsave', 'mailssave', 'sendmail'))


def analyze_with_rules(events: List[dict], base_url: str = '') -> dict:
    steps = build_steps_from_events(events, base_url)
    all_warnings: List[str] = []
    quality_issues = assess_recording_quality(events)
    all_warnings.extend(quality_issues)
    for i, ev in enumerate(events):
        if _event_needs_mail_tuning(ev):
            steps[i], w = apply_dynamic_subject_parameterization(steps[i], ev)
            all_warnings.extend(w)
        steps[i], w = normalize_step(steps[i], ev)
        steps[i]['ai_insight'] = {
            'description': steps[i].get('description', ''),
            'extractors': steps[i].get('variable_extractors') or [],
            'assertions_count': len(steps[i].get('assertions') or []),
            'bindings_applied': [],
            'bindings_skipped': [],
            'upstream_links': [],
            'uses_variables': sorted(set(re.findall(
                r'\{\{(\w+)\}\}',
                json.dumps({'headers': steps[i].get('headers'), 'body': steps[i].get('body'), 'url': steps[i].get('url')}),
            ))),
        }
        all_warnings.extend(w)

    return {
        'steps': steps,
        'dependencies': _infer_dependencies(steps),
        'quality_issues': quality_issues,
        'step_links': [],
        'warnings': all_warnings or ['已使用规则引擎分析（未配置 AI 或 AI 不可用）'],
        'suggestions': [
            '环境变量建议：username、plain_password、rsa_public_key（PEM 公钥）；Body 可用 pass=${rsa_encrypt({{plain_password}}, {{rsa_public_key}})}',
            '或预存加密 pass 到 password 变量，Body 使用 {{password}}',
            '测试套件需绑定执行环境',
        ],
    }


def _infer_dependencies(steps: List[dict]) -> List[str]:
    deps: List[str] = []
    names = [s.get('name', '') for s in steps]
    for i, step in enumerate(steps):
        if i == 0:
            continue
        text = json.dumps(step.get('headers') or []) + json.dumps(step.get('body') or {})
        for var in re.findall(r'\{\{(\w+)\}\}', text):
            for j in range(i):
                prev_extractors = steps[j].get('variable_extractors') or []
                if any(e.get('name') == var for e in prev_extractors):
                    deps.append(f'步骤{i + 1}「{names[i]}」依赖步骤{j + 1}「{names[j]}」的 {{{{{var}}}}}')
                    break
    return deps


def _format_step_links(links: List[dict], event_map: Dict[int, dict]) -> List[str]:
    deps: List[str] = []
    for item in links or []:
        if not isinstance(item, dict):
            continue
        var = item.get('variable') or ''
        used_in = item.get('used_in') or ''
        from_id = item.get('from_event_id')
        to_id = item.get('to_event_id')
        if from_id is not None and to_id is not None:
            deps.append(f'事件#{to_id} 的 {used_in or "字段"} 使用事件#{from_id} 的 {var}')
        elif var and used_in:
            deps.append(f'{used_in} ← {var}')
    return deps


def merge_ai_result(
    events: List[dict],
    base_url: str,
    ai_payload: dict,
) -> dict:
    event_map = {ev['id']: ev for ev in events if ev.get('id') is not None}
    base_steps = build_steps_from_events(events, base_url)
    enrichment_map = {}
    for item in ai_payload.get('enrichments') or []:
        eid = item.get('event_id')
        if eid is not None:
            enrichment_map[int(eid)] = item

    if ai_payload.get('steps') and not enrichment_map:
        return analyze_with_rules(events, base_url)

    quality_issues = list(assess_recording_quality(events))
    quality_issues.extend(ai_payload.get('quality_issues') or [])

    all_warnings: List[str] = list(quality_issues)
    final_steps: List[dict] = []

    for i, base in enumerate(base_steps):
        ev = event_map.get(base.get('event_id')) or events[i]
        enrichment = enrichment_map.get(ev.get('id'), {})
        step, w, _ = merge_ai_enrichment(base, enrichment, ev)
        if _event_needs_mail_tuning(ev):
            step, w2 = apply_dynamic_subject_parameterization(step, ev)
            w.extend(w2)
        final_steps.append(step)
        all_warnings.extend(w)

    step_links = ai_payload.get('step_links') or []
    link_deps = _format_step_links(step_links, event_map)
    dependencies = link_deps or ai_payload.get('dependencies') or _infer_dependencies(final_steps)
    suggestions = list(ai_payload.get('suggestions') or [])

    if not any('auth_url' in str(s) for s in suggestions):
        suggestions.append('环境变量需配置 auth_url（含 https://）、username、password（加密 pass）')

    return {
        'steps': final_steps,
        'dependencies': dependencies,
        'step_links': step_links,
        'quality_issues': quality_issues,
        'warnings': all_warnings,
        'suggestions': suggestions,
    }


def finalize_analysis_result(result: dict) -> dict:
    """保存前最后一轮校验（保留 event_id 供保存时关联）。"""
    warnings = list(result.get('warnings') or [])
    result['warnings'] = warnings
    return result
