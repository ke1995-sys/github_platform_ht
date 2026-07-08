"""UI 自动化：环境变量解析与启动地址校验。"""
from typing import Any, Dict, Optional, Tuple

from apps.api_testing.execution_engine import get_variable_value, normalize_runtime_variables, set_variable_value

from .runtime_variables import resolve_step_text

UI_ENV_ERROR_NO_ENVIRONMENT = 'no_environment'
UI_ENV_ERROR_MISSING_BASE_URL = 'missing_base_url'
UI_ENV_ERROR_INVALID_ENVIRONMENT = 'invalid_environment'


def get_variable_environment_for_suite(test_suite):
    """优先套件绑定环境，否则回退到当前 UI 项目/全局激活环境。"""
    from apps.api_testing.models import Environment

    bound = getattr(test_suite, 'variable_environment', None)
    if bound:
        return bound

    project = getattr(test_suite, 'project', None)
    if project:
        active_local = Environment.objects.filter(
            module='UI',
            scope='LOCAL',
            ui_project=project,
            is_active=True,
        ).first()
        if active_local:
            return active_local

    return Environment.objects.filter(module='UI', scope='GLOBAL', is_active=True).first()


def resolve_ui_environment_for_project(project, environment_id: Optional[int] = None):
    """解析单用例执行使用的环境；environment_id 为空时回退项目激活环境。"""
    from apps.api_testing.models import Environment

    if environment_id:
        return Environment.objects.filter(id=environment_id, module='UI').first()

    if not project:
        return None

    active_local = Environment.objects.filter(
        module='UI',
        scope='LOCAL',
        ui_project=project,
        is_active=True,
    ).first()
    if active_local:
        return active_local

    return Environment.objects.filter(module='UI', scope='GLOBAL', is_active=True).first()


def build_ui_execution_variables(test_suite, row: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """合并环境变量与参数化数据行，供步骤 {{变量}} 使用。"""
    var_env = get_variable_environment_for_suite(test_suite)
    return build_variables_from_environment(var_env, row)


def build_variables_from_environment(environment, row: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    pool = normalize_runtime_variables(environment.variables if environment else {})
    for key, value in (row or {}).items():
        set_variable_value(pool, key, value)
    return pool


def resolve_ui_start_url(variables: Optional[Dict[str, Any]] = None) -> str:
    """从变量池解析启动 URL（仅认 base_url）。"""
    if not variables:
        return ''
    base = get_variable_value(variables, 'base_url')
    if not base:
        return ''
    return str(resolve_step_text(str(base), variables)).strip()


def validate_ui_environment_for_run(environment) -> Tuple[bool, str, str]:
    """
    运行前校验环境配置。
    返回 (ok, error_code, message)
    """
    if not environment:
        return False, UI_ENV_ERROR_NO_ENVIRONMENT, '请先选择执行环境'

    start_url = resolve_ui_start_url(build_variables_from_environment(environment))
    if not start_url:
        return (
            False,
            UI_ENV_ERROR_MISSING_BASE_URL,
            '当前环境未配置 base_url，请在 UI 环境管理中为变量 base_url 填写项目地址（如 https://test.xxx.com）',
        )
    return True, '', ''


def validate_ui_startup_for_suite(test_suite) -> Tuple[bool, str, str]:
    environment = get_variable_environment_for_suite(test_suite)
    return validate_ui_environment_for_run(environment)


def validate_ui_startup_for_case(project, environment_id: Optional[int] = None) -> Tuple[bool, str, str]:
    environment = resolve_ui_environment_for_project(project, environment_id)
    if environment_id and not environment:
        return False, UI_ENV_ERROR_INVALID_ENVIRONMENT, '所选执行环境不存在或无权访问'
    return validate_ui_environment_for_run(environment)
