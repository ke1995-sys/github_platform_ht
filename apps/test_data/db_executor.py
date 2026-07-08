"""安全的数据库连接与 SQL 执行（仅 SELECT / 受控 DML）。"""
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from django.conf import settings

from .crypto_utils import decrypt_secret
from .models import DatabaseConnection

logger = logging.getLogger(__name__)

FORBIDDEN_SQL_PATTERN = re.compile(
    r'\b(DROP|TRUNCATE|ALTER|CREATE|GRANT|REVOKE|LOAD\s+DATA|INTO\s+OUTFILE)\b',
    re.IGNORECASE,
)


def _replace_template_vars(text: str, variables: Optional[Dict[str, Any]] = None) -> str:
    if not text or not variables:
        return text or ''
    result = text
    for key, value in variables.items():
        if value is None:
            continue
        result = result.replace(f'{{{{{key}}}}}', str(value))
    return result


def _get_connection_params(connection: DatabaseConnection) -> dict:
    password = decrypt_secret(connection.password_encrypted)
    return {
        'host': connection.host,
        'port': int(connection.port or 3306),
        'user': connection.username,
        'password': password,
        'database': connection.database,
        'charset': 'utf8mb4',
        'connect_timeout': 10,
        'read_timeout': 30,
        'write_timeout': 30,
    }


def _connect_mysql(params: dict):
    import pymysql

    return pymysql.connect(**params, cursorclass=pymysql.cursors.DictCursor)


def test_connection(connection: DatabaseConnection) -> Tuple[bool, str]:
    try:
        params = _get_connection_params(connection)
        if connection.db_type == 'mysql':
            conn = _connect_mysql(params)
            conn.close()
            return True, '连接成功'
        return False, f'不支持的数据库类型: {connection.db_type}'
    except Exception as exc:
        logger.exception('数据库连接测试失败')
        return False, str(exc)


def execute_select(
    connection: DatabaseConnection,
    sql: str,
    variables: Optional[Dict[str, Any]] = None,
    max_rows: int = 100,
) -> List[Dict[str, Any]]:
    rendered_sql = _replace_template_vars(sql.strip(), variables)
    if not rendered_sql.upper().startswith('SELECT'):
        raise ValueError('仅允许 SELECT 查询作为参数数据源或断言')
    if FORBIDDEN_SQL_PATTERN.search(rendered_sql):
        raise ValueError('SQL 包含不允许的关键字')

    if connection.db_type != 'mysql':
        raise ValueError(f'暂不支持数据库类型: {connection.db_type}')

    params = _get_connection_params(connection)
    conn = _connect_mysql(params)
    try:
        with conn.cursor() as cursor:
            cursor.execute(rendered_sql)
            rows = cursor.fetchmany(max_rows + 1)
            if len(rows) > max_rows:
                raise ValueError(f'查询结果超过最大行数限制 {max_rows}')
            return [dict(row) for row in rows]
    finally:
        conn.close()


def execute_write(
    connection: DatabaseConnection,
    sql: str,
    variables: Optional[Dict[str, Any]] = None,
) -> int:
    """执行 INSERT/UPDATE/DELETE，返回影响行数。"""
    rendered_sql = _replace_template_vars(sql.strip(), variables)
    upper = rendered_sql.upper()
    if not upper.startswith(('INSERT', 'UPDATE', 'DELETE')):
        raise ValueError('仅允许 INSERT / UPDATE / DELETE')
    if FORBIDDEN_SQL_PATTERN.search(rendered_sql):
        raise ValueError('SQL 包含不允许的关键字')

    if not getattr(settings, 'TEST_DATA_ALLOW_DML', True):
        raise ValueError('当前环境禁止数据库写入操作')

    if connection.db_type != 'mysql':
        raise ValueError(f'暂不支持数据库类型: {connection.db_type}')

    params = _get_connection_params(connection)
    conn = _connect_mysql(params)
    try:
        with conn.cursor() as cursor:
            affected = cursor.execute(rendered_sql)
            conn.commit()
            return affected
    finally:
        conn.close()
