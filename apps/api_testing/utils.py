import copy
import json
import logging
import time

from django.utils import timezone

from .models import RequestHistory
from .variable_resolver import VariableResolver

logger = logging.getLogger(__name__)


def execute_assertions(response, assertions, variables=None, resolver=None):
    """执行断言验证"""
    results = []

    for assertion in assertions:
        result = {
            'name': assertion.get('name', '未命名断言'),
            'type': assertion.get('type'),
            'passed': False,
            'expected': assertion.get('expected'),
            'actual': None,
            'error': None,
        }

        try:
            assertion_type = assertion.get('type')
            expected = assertion.get('expected')
            actual = None
            passed = False

            if assertion_type in ('db_query', 'db_execute'):
                from apps.test_data.db_assertions import execute_db_assertions
                db_results = execute_db_assertions([assertion], variables=variables, resolver=resolver)
                if db_results:
                    result.update(db_results[0])
                results.append(result)
                continue

            if assertion_type == 'status_code':
                actual = response.status_code
                passed = actual == expected

            elif assertion_type == 'response_time':
                actual = assertion.get('actual_time')
                passed = actual <= expected if actual else False

            elif assertion_type == 'contains':
                text = response.text or ''
                pattern = str(expected)
                actual = text[:200] + '...' if len(text) > 200 else text
                passed = pattern in str(text)

            elif assertion_type == 'json_path':
                json_path = assertion.get('json_path', '')
                expected_value = assertion.get('expected')
                actual = None
                passed = False

                try:
                    content_type = response.headers.get('content-type', '').lower()
                    if 'application/json' not in content_type:
                        raise ValueError(f"响应不是JSON格式，Content-Type: {content_type}")

                    response_json = json.loads(response.text)

                    if not json_path:
                        raise ValueError("JSON路径表达式不能为空")

                    from jsonpath_ng.ext import parse
                    matches = parse(json_path).find(response_json)
                    actual = matches[0].value if matches else None
                    passed = str(actual) == str(expected_value)
                    result['actual'] = actual
                except json.JSONDecodeError as exc:
                    result['error'] = f"JSON解析失败: {str(exc)}"
                    result['actual'] = None
                except ImportError as exc:
                    result['error'] = f"缺少依赖库: {str(exc)}，请安装jsonpath-ng"
                    result['actual'] = None
                except Exception as exc:
                    result['error'] = f"执行错误: {str(exc)}"
                    result['actual'] = None

            elif assertion_type == 'header':
                header_name = assertion.get('header_name', '')
                expected_value = assertion.get('expected_value')
                actual = response.headers.get(header_name)
                passed = actual == expected_value

            elif assertion_type == 'equals':
                actual = response.text.strip()
                passed = actual == str(expected).strip()

            if 'actual' not in result or result['actual'] is None:
                result['actual'] = actual
            result['passed'] = passed

        except Exception as exc:
            result['error'] = str(exc)
            result['passed'] = False

        results.append(result)

    return results


def _run_single_api_suite_iteration(
    test_suite,
    environment,
    executed_by,
    runtime_variables,
    iteration_index=0,
    batch_id='',
    data_row=None,
):
    from .models import TestExecution
    from .execution_engine import evaluate_suite_step, set_variable_value

    resolver = VariableResolver()
    execution = TestExecution.objects.create(
        test_suite=test_suite,
        status='RUNNING',
        start_time=timezone.now(),
        executed_by=executed_by,
        data_iteration_batch=batch_id or '',
        data_driven_summary={
            'iteration_index': iteration_index,
            'data_row': data_row or {},
        } if batch_id else {},
    )

    suite_requests = test_suite.testsuiterequest_set.filter(enabled=True).order_by('order')
    execution.total_requests = suite_requests.count()
    execution.save()

    results = []
    passed_count = 0
    failed_count = 0

    for suite_request in suite_requests:
        api_request = suite_request.request
        try:
            step_result = evaluate_suite_step(
                api_request=api_request,
                suite_request_assertions=suite_request.assertions,
                variables=runtime_variables,
                resolver=resolver,
            )
            prepared = step_result['prepared']
            response = step_result['response']
            response_time = step_result['response_time']
            assertions_results = step_result['assertions_results']
            passed = step_result['passed']
            error_message = step_result['error_message']

            for name, value in step_result['extracted_variables'].items():
                set_variable_value(runtime_variables, name, value)

            if passed:
                passed_count += 1
            else:
                failed_count += 1

            history = RequestHistory.objects.create(
                request=api_request,
                environment=environment,
                request_data={
                    'url': prepared['url'],
                    'method': api_request.method,
                    'headers': prepared['headers'],
                    'params': prepared['params'],
                    'body': prepared['body_data'],
                },
                response_data={
                    'headers': dict(response.headers),
                    'body': response.text,
                    'json': response.json() if response.headers.get('content-type', '').startswith('application/json') else None,
                },
                status_code=response.status_code,
                response_time=response_time,
                assertions_results=assertions_results,
                executed_by=executed_by,
            )

            results.append({
                'name': api_request.name,
                'method': api_request.method,
                'url': prepared['url'],
                'request_id': api_request.id,
                'history_id': history.id,
                'status_code': response.status_code,
                'response_time': response_time,
                'passed': passed,
                'error': error_message,
                'assertions_results': assertions_results,
                'extracted_variables': step_result['extracted_names'],
            })
        except Exception as exc:
            failed_count += 1
            results.append({
                'name': api_request.name,
                'method': api_request.method,
                'url': api_request.url,
                'request_id': api_request.id,
                'history_id': None,
                'passed': False,
                'error': str(exc),
            })

    execution.end_time = timezone.now()
    execution.passed_requests = passed_count
    execution.failed_requests = failed_count
    execution.status = 'COMPLETED' if failed_count == 0 else 'FAILED'
    execution.results = results
    execution.save()

    return {
        'passed': failed_count == 0,
        'success': failed_count == 0,
        'execution_id': execution.id,
        'passed_count': passed_count,
        'failed_count': failed_count,
        'total_count': execution.total_requests,
        'results': results,
        'iteration_index': iteration_index,
        'data_row': data_row or {},
    }


def resolve_api_suite_data_source(test_suite):
    """解析套件数据驱动数据源：优先用例绑定，兼容套件级旧配置。"""
    if getattr(test_suite, 'parameter_data_source_id', None):
        return test_suite.parameter_data_source

    seen = {}
    suite_requests = test_suite.testsuiterequest_set.filter(enabled=True).select_related(
        'request__parameter_data_source'
    ).order_by('order')
    for suite_request in suite_requests:
        data_source = getattr(suite_request.request, 'parameter_data_source', None)
        if data_source and data_source.is_active and data_source.id not in seen:
            seen[data_source.id] = data_source
    if not seen:
        return None
    if len(seen) > 1:
        ids = list(seen.keys())
        logger.warning('套件内存在多个参数数据源 %s，将按步骤顺序使用第一个', ids)
    return next(iter(seen.values()))


def execute_test_suite(test_suite, environment, executed_by):
    """执行测试套件并返回结果，支持参数数据源按行循环。"""
    from .execution_engine import normalize_runtime_variables, set_variable_value
    from apps.test_data.data_source_service import run_with_data_rows

    try:
        base_variables = normalize_runtime_variables(
            test_suite.environment.variables if test_suite.environment else {}
        )
        data_source = resolve_api_suite_data_source(test_suite)
        fail_fast = getattr(test_suite, 'data_driven_fail_fast', False)

        if not data_source:
            return _run_single_api_suite_iteration(
                test_suite, environment, executed_by, copy.deepcopy(base_variables)
            )

        def run_once(row, iteration_index, batch_id):
            iteration_vars = copy.deepcopy(base_variables)
            for key, value in (row or {}).items():
                set_variable_value(iteration_vars, key, value)
            return _run_single_api_suite_iteration(
                test_suite,
                environment,
                executed_by,
                iteration_vars,
                iteration_index=iteration_index,
                batch_id=batch_id,
                data_row=row,
            )

        summary = run_with_data_rows(
            data_source,
            fail_fast=fail_fast,
            base_variables=base_variables,
            run_once=run_once,
        )
        last_iteration = summary['iterations'][-1] if summary.get('iterations') else {}
        return {
            'success': summary.get('success', False),
            'data_driven': True,
            'batch_id': summary.get('batch_id'),
            'total_iterations': summary.get('total_iterations'),
            'executed_iterations': summary.get('executed_iterations'),
            'passed_iterations': summary.get('passed_iterations'),
            'failed_iterations': summary.get('failed_iterations'),
            'iterations': summary.get('iterations'),
            'execution_id': last_iteration.get('execution_id'),
            'passed_count': summary.get('passed_iterations', 0),
            'failed_count': summary.get('failed_iterations', 0),
            'results': summary.get('iterations'),
        }
    except Exception as exc:
        return {'success': False, 'error': str(exc)}


def execute_api_request(api_request, environment, executed_by):
    """执行单个API请求并返回结果"""
    import requests

    try:
        resolver = VariableResolver()
        variables = {}
        if environment:
            variables.update(environment.variables)

        url = _replace_variables(api_request.url, variables)
        url = resolver.resolve(url)

        headers = {}
        if isinstance(api_request.headers, list):
            for header_item in api_request.headers:
                if header_item.get('enabled', True) and header_item.get('key'):
                    key = header_item['key']
                    value = _replace_variables(str(header_item.get('value', '')), variables)
                    value = resolver.resolve(value)
                    headers[key] = value
        else:
            headers = api_request.headers.copy()
            for key, value in headers.items():
                headers[key] = _replace_variables(str(value), variables)
                headers[key] = resolver.resolve(headers[key])

        params = api_request.params.copy() if api_request.params else {}
        for key, value in params.items():
            params[key] = _replace_variables(str(value), variables)
            params[key] = resolver.resolve(params[key])

        body_data = None
        if api_request.body and api_request.method in ['POST', 'PUT', 'PATCH']:
            if api_request.body.get('type') == 'json':
                body_data = api_request.body.get('data', {})
                body_data = _replace_variables_in_dict(body_data, variables)
                body_data = _resolve_variables_in_dict(body_data, resolver)

        start_time = time.time()
        response = requests.request(
            method=api_request.method,
            url=url,
            headers=headers,
            params=params,
            json=body_data,
            timeout=30,
        )
        response_time = (time.time() - start_time) * 1000

        assertions = api_request.assertions or []
        for assertion in assertions:
            if assertion.get('type') == 'response_time':
                assertion['actual_time'] = response_time

        assertions_results = execute_assertions(response, assertions, variables=variables, resolver=resolver)

        history = RequestHistory.objects.create(
            request=api_request,
            environment=environment,
            request_data={
                'url': url,
                'method': api_request.method,
                'headers': headers,
                'params': params,
                'body': body_data,
            },
            response_data={
                'headers': dict(response.headers),
                'body': response.text,
                'json': response.json() if response.headers.get('content-type', '').startswith('application/json') else None,
            },
            status_code=response.status_code,
            response_time=response_time,
            assertions_results=assertions_results,
            executed_by=executed_by,
        )

        return {
            'success': True,
            'history_id': history.id,
            'status_code': response.status_code,
            'response_time': response_time,
            'assertions_results': assertions_results,
            'response_data': {
                'headers': dict(response.headers),
                'body': response.text,
                'json': response.json() if response.headers.get('content-type', '').startswith('application/json') else None,
            },
        }

    except Exception as exc:
        return {'success': False, 'error': str(exc)}


def _replace_variables(text, variables):
    if not isinstance(text, str):
        return text

    result = text
    for key, value in (variables or {}).items():
        if isinstance(value, dict):
            replacement = str(value.get('currentValue', '') or value.get('initialValue', ''))
        else:
            replacement = str(value) if value is not None else ''
        result = result.replace(f'{{{{{key}}}}}', replacement)
    return result


def _replace_variables_in_dict(data, variables):
    if isinstance(data, dict):
        return {k: _replace_variables_in_dict(v, variables) for k, v in data.items()}
    if isinstance(data, list):
        return [_replace_variables_in_dict(item, variables) for item in data]
    if isinstance(data, str):
        return _replace_variables(data, variables)
    return data


def _resolve_variables_in_dict(data, resolver):
    if isinstance(data, dict):
        return {k: _resolve_variables_in_dict(v, resolver) for k, v in data.items()}
    if isinstance(data, list):
        return [_resolve_variables_in_dict(item, resolver) for item in data]
    if isinstance(data, str):
        return resolver.resolve(data)
    return data
