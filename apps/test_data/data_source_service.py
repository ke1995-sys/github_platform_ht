"""参数数据源：内联 JSON / CSV / SQL 行加载与套件数据驱动执行。"""
import csv
import io
import json
import logging
import uuid
from typing import Any, Callable, Dict, List, Optional

from .db_executor import execute_select
from .models import ParameterDataSource

logger = logging.getLogger(__name__)


def _apply_column_mapping(row: Dict[str, Any], mapping: Optional[Dict[str, str]]) -> Dict[str, Any]:
    if not mapping:
        return dict(row)
    result = {}
    for var_name, col_name in mapping.items():
        if col_name in row:
            result[var_name] = row[col_name]
    for key, value in row.items():
        if key not in result.values() and key not in mapping:
            result[key] = value
    return result


def fetch_data_rows(data_source: ParameterDataSource, variables: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    if not data_source:
        return [{}]

    source_type = data_source.source_type
    max_rows = data_source.max_rows or 100
    mapping = data_source.column_mapping or {}

    if source_type == ParameterDataSource.SOURCE_INLINE_JSON:
        content = (data_source.inline_content or '').strip()
        if not content:
            return [{}]
        data = json.loads(content)
        if not isinstance(data, list):
            raise ValueError('内联 JSON 必须是对象数组，例如 [{"username":"a"}]')
        rows = data[:max_rows]
        return [_apply_column_mapping(row if isinstance(row, dict) else {'value': row}, mapping) for row in rows]

    if source_type == ParameterDataSource.SOURCE_CSV:
        content = data_source.csv_content or ''
        if not content.strip():
            return [{}]
        reader = csv.DictReader(io.StringIO(content)) if data_source.csv_has_header else None
        rows = []
        if reader:
            for i, row in enumerate(reader):
                if i >= max_rows:
                    break
                rows.append(_apply_column_mapping(dict(row), mapping))
        else:
            plain_reader = csv.reader(io.StringIO(content))
            for i, parts in enumerate(plain_reader):
                if i >= max_rows:
                    break
                row = {f'col_{idx + 1}': val for idx, val in enumerate(parts)}
                rows.append(_apply_column_mapping(row, mapping))
        return rows or [{}]

    if source_type == ParameterDataSource.SOURCE_SQL:
        if not data_source.connection_id:
            raise ValueError('SQL 数据源未绑定数据库连接')
        if not (data_source.query_sql or '').strip():
            raise ValueError('SQL 数据源未配置查询语句')
        raw_rows = execute_select(
            data_source.connection,
            data_source.query_sql,
            variables=variables,
            max_rows=max_rows,
        )
        return [_apply_column_mapping(row, mapping) for row in raw_rows]

    return [{}]


def merge_row_into_pool(pool: Dict[str, Any], row: Dict[str, Any]) -> None:
    """将数据行合并进运行时变量池（扁平 key）。"""
    if not row:
        return
    for key, value in row.items():
        if key:
            pool[key] = value


def flatten_variables_for_templates(variables: Dict[str, Any]) -> Dict[str, Any]:
    """将 normalize 后的变量池转为 {{key}} 替换用的扁平 dict。"""
    flat = {}
    for key, value in (variables or {}).items():
        if isinstance(value, dict) and 'currentValue' in value:
            flat[key] = value.get('currentValue')
        else:
            flat[key] = value
    return flat


def run_with_data_rows(
    data_source: Optional[ParameterDataSource],
    *,
    fail_fast: bool = True,
    base_variables: Optional[Dict[str, Any]] = None,
    run_once: Callable[[Dict[str, Any], int, str], Dict[str, Any]],
) -> Dict[str, Any]:
    """
    数据驱动外层循环。
    run_once(row_vars, iteration_index, batch_id) -> result dict with at least 'passed' or 'success'
    """
    batch_id = uuid.uuid4().hex
    rows = fetch_data_rows(data_source, variables=flatten_variables_for_templates(base_variables or {})) if data_source else [{}]

    iteration_results = []
    total_passed = 0
    total_failed = 0

    for index, row in enumerate(rows):
        iteration_result = run_once(row, index, batch_id)
        iteration_results.append(iteration_result)
        passed = iteration_result.get('passed', iteration_result.get('success', False))
        if passed:
            total_passed += 1
        else:
            total_failed += 1
            if fail_fast:
                break

    overall_passed = total_failed == 0 and total_passed == len(iteration_results)
    return {
        'data_driven': bool(data_source),
        'batch_id': batch_id,
        'total_iterations': len(rows),
        'executed_iterations': len(iteration_results),
        'passed_iterations': total_passed,
        'failed_iterations': total_failed,
        'passed': overall_passed,
        'success': overall_passed,
        'iterations': iteration_results,
    }
