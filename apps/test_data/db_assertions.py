"""数据库断言与写入步骤。"""
from typing import Any, Dict, Optional, Tuple

from .db_executor import execute_select, execute_write
from .models import DatabaseConnection


def _resolve_vars(text: str, variables: Optional[Dict[str, Any]], resolver) -> str:
    if not text:
        return text
    flat = {}
    for key, value in (variables or {}).items():
        if isinstance(value, dict) and 'currentValue' in value:
            flat[key] = value.get('currentValue')
        else:
            flat[key] = value
    result = text
    for key, value in flat.items():
        if value is not None:
            result = result.replace(f'{{{{{key}}}}}', str(value))
    if resolver:
        result = resolver.resolve(result)
    return result


def _get_connection(assertion: dict) -> DatabaseConnection:
    connection_id = assertion.get('connection_id') or assertion.get('connection')
    if not connection_id:
        raise ValueError('未指定数据库连接')
    connection = DatabaseConnection.objects.filter(id=connection_id, is_active=True).first()
    if not connection:
        raise ValueError(f'数据库连接不存在: {connection_id}')
    return connection


def run_db_query_assertion(
    assertion: dict,
    variables: Optional[Dict[str, Any]] = None,
    resolver=None,
) -> Tuple[bool, Any, Optional[str]]:
    connection = _get_connection(assertion)
    sql = _resolve_vars(assertion.get('sql') or assertion.get('query') or '', variables, resolver)
    expected = assertion.get('expected')
    field = assertion.get('field') or assertion.get('json_path')
    operator = (assertion.get('operator') or 'equals').lower()
    max_rows = int(assertion.get('max_rows') or 1)

    rows = execute_select(connection, sql, variables=_flat_vars(variables), max_rows=max_rows)
    if not rows:
        actual = None
        if operator == 'row_count':
            actual = 0
            passed = str(actual) == str(expected)
            return passed, actual, None
        return False, None, '查询无结果'

    if operator == 'row_count':
        actual = len(rows)
        passed = str(actual) == str(expected)
        return passed, actual, None

    first = rows[0]
    if field:
        actual = first.get(field.lstrip('$.'))
    else:
        actual = first

    if operator in ('contains', 'include'):
        passed = str(expected) in str(actual)
    elif operator in ('gt', 'greater'):
        passed = float(actual) > float(expected)
    elif operator in ('gte', 'ge'):
        passed = float(actual) >= float(expected)
    else:
        passed = str(actual) == str(expected)

    return passed, actual, None


def run_db_execute_step(
    step: dict,
    variables: Optional[Dict[str, Any]] = None,
    resolver=None,
) -> Tuple[bool, Any, Optional[str]]:
    connection = _get_connection(step)
    sql = _resolve_vars(step.get('sql') or '', variables, resolver)
    affected = execute_write(connection, sql, variables=_flat_vars(variables))
    return True, affected, None


def _flat_vars(variables: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    flat = {}
    for key, value in (variables or {}).items():
        if isinstance(value, dict) and 'currentValue' in value:
            flat[key] = value.get('currentValue')
        else:
            flat[key] = value
    return flat


def execute_db_assertions(
    assertions: list,
    variables: Optional[Dict[str, Any]] = None,
    resolver=None,
) -> list:
    results = []
    for assertion in assertions or []:
        result = {
            'name': assertion.get('name', '数据库断言'),
            'type': assertion.get('type'),
            'passed': False,
            'expected': assertion.get('expected'),
            'actual': None,
            'error': None,
        }
        try:
            assertion_type = assertion.get('type')
            if assertion_type == 'db_execute':
                passed, actual, error = run_db_execute_step(assertion, variables, resolver)
            else:
                passed, actual, error = run_db_query_assertion(assertion, variables, resolver)
            result['passed'] = passed
            result['actual'] = actual
            result['error'] = error
        except Exception as exc:
            result['error'] = str(exc)
            result['passed'] = False
        results.append(result)
    return results
