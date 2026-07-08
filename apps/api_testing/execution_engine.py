"""
API 测试执行引擎：支持测试套件步骤间变量传递（P0）
"""
import copy
import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

import requests

from .utils import execute_assertions
from .variable_resolver import VariableResolver

logger = logging.getLogger(__name__)


def normalize_runtime_variables(env_variables: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """将环境变量规范为运行时可写的变量池（深拷贝，避免污染原始环境配置）。"""
    return copy.deepcopy(env_variables or {})


def get_variable_value(variables: Dict[str, Any], key: str) -> str:
    value = variables.get(key)
    if isinstance(value, dict):
        return str(value.get('currentValue', '') or value.get('initialValue', '') or '')
    return str(value) if value is not None else ''


def set_variable_value(variables: Dict[str, Any], key: str, value: Any) -> None:
    if not key:
        return
    text = '' if value is None else str(value)
    existing = variables.get(key)
    if isinstance(existing, dict):
        existing['currentValue'] = text
        if not existing.get('initialValue'):
            existing['initialValue'] = text
    else:
        variables[key] = text


def replace_variables(text: Any, variables: Dict[str, Any]) -> Any:
    if not isinstance(text, str):
        return text

    result = text
    for key in variables.keys():
        replacement = get_variable_value(variables, key)
        result = result.replace(f'{{{{{key}}}}}', replacement)
    return result


def replace_variables_in_dict(data: Any, variables: Dict[str, Any]) -> Any:
    if isinstance(data, dict):
        return {k: replace_variables_in_dict(v, variables) for k, v in data.items()}
    if isinstance(data, list):
        return [replace_variables_in_dict(item, variables) for item in data]
    if isinstance(data, str):
        return replace_variables(data, variables)
    return data


def resolve_variables_in_dict(data: Any, resolver: VariableResolver) -> Any:
    if isinstance(data, dict):
        return {k: resolve_variables_in_dict(v, resolver) for k, v in data.items()}
    if isinstance(data, list):
        return [resolve_variables_in_dict(item, resolver) for item in data]
    if isinstance(data, str):
        return resolver.resolve(data)
    return data


def resolve_assertions(
    assertions: List[dict],
    variables: Dict[str, Any],
    resolver: VariableResolver,
    response_time: Optional[float] = None,
) -> List[dict]:
    resolved = copy.deepcopy(assertions or [])
    for assertion in resolved:
        if assertion.get('type') == 'response_time' and response_time is not None:
            assertion['actual_time'] = response_time

        for field in ('expected', 'expected_value', 'json_path'):
            if field in assertion and isinstance(assertion[field], str):
                assertion[field] = replace_variables(assertion[field], variables)
                assertion[field] = resolver.resolve(assertion[field])
    return resolved


def extract_variables_from_response(
    response: requests.Response,
    extractors: List[dict],
    variables: Optional[Dict[str, Any]] = None,
    resolver: Optional[VariableResolver] = None,
) -> Dict[str, str]:
    extracted: Dict[str, str] = {}
    if not extractors:
        return extracted

    response_json = None
    for item in extractors:
        if not item or item.get('enabled', True) is False:
            continue

        name = (item.get('name') or '').strip()
        extractor_type = item.get('type', 'json_path')
        expression = (item.get('expression') or '').strip()
        if not name or not expression:
            continue

        if variables is not None:
            expression = replace_variables(expression, variables)
        if resolver is not None:
            expression = resolver.resolve(expression)

        if '{{' in expression and '}}' in expression:
            logger.warning(
                '变量提取失败 [%s]: JSONPath 中仍有未替换变量，请绑定参数数据源或在环境中设置: %s',
                name,
                expression,
            )
            continue

        try:
            if extractor_type == 'header':
                value = response.headers.get(expression)
            else:
                if response_json is None:
                    response_json = response.json()
                from jsonpath_ng.ext import parse
                matches = parse(expression).find(response_json)
                value = matches[0].value if matches else None

            if value is not None:
                extracted[name] = str(value)
        except Exception as exc:
            logger.warning('变量提取失败 [%s]: %s', name, exc)

    return extracted


def prepare_request_payload(
    api_request,
    variables: Dict[str, Any],
    resolver: VariableResolver,
    overrides: Optional[dict] = None,
) -> Dict[str, Any]:
    overrides = overrides or {}
    method = overrides.get('method', api_request.method)
    request_url = overrides.get('url', api_request.url)
    request_headers = overrides.get('headers', api_request.headers)
    request_params = overrides.get('params', api_request.params)
    request_body = overrides.get('body', api_request.body)

    url = replace_variables(request_url or '', variables)
    url = resolver.resolve(url)

    headers = {}
    if isinstance(request_headers, list):
        for header_item in request_headers:
            if header_item.get('enabled', True) and header_item.get('key'):
                key = header_item['key']
                value = replace_variables(str(header_item.get('value', '')), variables)
                value = resolver.resolve(value)
                headers[key] = value
    elif isinstance(request_headers, dict):
        for key, value in request_headers.items():
            headers[key] = resolver.resolve(replace_variables(str(value), variables))

    params = copy.deepcopy(request_params or {})
    if isinstance(params, dict):
        for key, value in params.items():
            params[key] = resolver.resolve(replace_variables(str(value), variables))

    body_data = None
    body_type = 'none'
    if request_body and method in ['POST', 'PUT', 'PATCH', 'DELETE']:
        body_type = request_body.get('type', 'none')
        body_content = request_body.get('data')

        if body_type == 'json':
            if isinstance(body_content, dict):
                body_data = replace_variables_in_dict(body_content, variables)
                body_data = resolve_variables_in_dict(body_data, resolver)
            else:
                body_data = body_content
        elif body_type == 'raw':
            if isinstance(body_content, str):
                body_data = resolver.resolve(replace_variables(body_content, variables))
            else:
                body_data = body_content
        elif body_type in ['form-data', 'x-www-form-urlencoded']:
            body_data = resolve_variables_in_dict(
                replace_variables_in_dict(body_content, variables),
                resolver,
            )
        else:
            body_data = body_content

    return {
        'method': method,
        'url': url,
        'headers': headers,
        'params': params,
        'body_data': body_data,
        'body_type': body_type,
    }


def send_prepared_request(prepared: Dict[str, Any], timeout: int = 30) -> Tuple[requests.Response, float]:
    start_time = time.time()
    if prepared['body_type'] == 'raw':
        response = requests.request(
            method=prepared['method'],
            url=prepared['url'],
            headers=prepared['headers'],
            params=prepared['params'],
            data=prepared['body_data'],
            timeout=timeout,
        )
    else:
        response = requests.request(
            method=prepared['method'],
            url=prepared['url'],
            headers=prepared['headers'],
            params=prepared['params'],
            json=prepared['body_data'],
            timeout=timeout,
        )
    response_time = (time.time() - start_time) * 1000
    return response, response_time


def _normalize_suite_assertions(assertions: Optional[List[dict]]) -> List[dict]:
    normalized = copy.deepcopy(assertions or [])
    for assertion in normalized:
        if assertion.get('type') == 'status_code' and 'expected' not in assertion and 'value' in assertion:
            assertion['expected'] = assertion['value']
    return normalized


def evaluate_suite_step(
    *,
    api_request,
    suite_request_assertions: Optional[List[dict]],
    variables: Dict[str, Any],
    resolver: VariableResolver,
) -> Dict[str, Any]:
    prepared = prepare_request_payload(api_request, variables, resolver)
    response, response_time = send_prepared_request(prepared)

    suite_assertions = _normalize_suite_assertions(suite_request_assertions)
    if suite_assertions:
        raw_assertions = suite_assertions
    else:
        raw_assertions = api_request.assertions or []

    assertions = resolve_assertions(raw_assertions, variables, resolver, response_time)
    assertions_results = execute_assertions(response, assertions, variables=variables, resolver=resolver)

    passed = True
    error_message = ''

    if assertions_results:
        for assertion_result in assertions_results:
            if not assertion_result.get('passed', True):
                passed = False
                if assertion_result.get('error'):
                    detail = assertion_result['error']
                else:
                    detail = (
                        f"期望 {assertion_result.get('expected')}, "
                        f"实际 {assertion_result.get('actual')}"
                    )
                error_message = (
                    f"断言失败: {assertion_result.get('name', '未命名断言')} - {detail}"
                )
                break

    extracted = extract_variables_from_response(
        response,
        getattr(api_request, 'variable_extractors', None) or [],
        variables=variables,
        resolver=resolver,
    )
    extracted_names = list(extracted.keys())

    return {
        'prepared': prepared,
        'response': response,
        'response_time': response_time,
        'assertions_results': assertions_results,
        'passed': passed,
        'error_message': error_message,
        'extracted_variables': extracted,
        'extracted_names': extracted_names,
    }
