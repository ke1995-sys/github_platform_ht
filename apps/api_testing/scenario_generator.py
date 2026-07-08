"""
智能场景生成：依赖分析、步骤编排、变量提取、断言与 AI 造数（P1-P4）
"""
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from django.utils import timezone

from .ai_helpers import get_ai_config
from .models import (
    AIServiceConfig,
    ApiCollection,
    ApiProject,
    ApiRequest,
    AIGenerationRecord,
    Environment,
    TestSuite,
    TestSuiteRequest,
)
from .swagger_service import call_ai_chat, parse_swagger_endpoints

logger = logging.getLogger(__name__)

AUTH_HEADER = {'key': 'Authorization', 'value': 'Bearer {{accessToken}}', 'enabled': True, 'description': 'JWT'}
JSON_HEADER = {'key': 'Content-Type', 'value': 'application/json', 'enabled': True, 'description': ''}

LOGIN_PATTERNS = ('/auth/login', '/login', '/token', '/signin')
ID_PARAM_RE = re.compile(r'\{(\w+)\}')
PATH_ID_RE = re.compile(r'/(\d+)(/|$)')


def _append_log(record: AIGenerationRecord, message: str):
    ts = timezone.now().strftime('%Y-%m-%d %H:%M:%S')
    record.logs = (record.logs or '') + f'[{ts}] {message}\n'
    record.save(update_fields=['logs', 'updated_at'])


def normalize_path(url: str, base_url: str = '') -> str:
    text = (url or '').strip()
    if base_url and text.startswith(base_url):
        text = text[len(base_url):]
    text = PATH_ID_RE.sub(r'/{id}\2', text)
    if not text.startswith('/'):
        text = '/' + text.lstrip('/')
    return text


def extract_path_params(path: str) -> List[str]:
    return ID_PARAM_RE.findall(path)


def detect_resource_key(path: str) -> str:
    parts = [p for p in path.split('/') if p and p != '{id}']
    if not parts:
        return 'default'
    if parts[0] == 'api' and len(parts) > 1:
        return parts[1]
    return parts[0]


def group_endpoints_by_resource(endpoints: List[dict], base_url: str = '') -> Dict[str, List[dict]]:
    groups: Dict[str, List[dict]] = {}
    for ep in endpoints:
        path = normalize_path(ep.get('url', ''), base_url)
        key = detect_resource_key(path)
        item = dict(ep)
        item['_normalized_path'] = path
        groups.setdefault(key, []).append(item)
    return groups


def classify_endpoint(ep: dict) -> str:
    method = (ep.get('method') or 'GET').upper()
    path = ep.get('_normalized_path') or normalize_path(ep.get('url', ''))
    if method == 'POST' and '{id}' not in path:
        return 'create'
    if method in ('GET', 'HEAD') and '{id}' in path:
        return 'detail'
    if method in ('GET', 'HEAD') and '{id}' not in path:
        return 'list'
    if method in ('PUT', 'PATCH') and '{id}' in path:
        return 'update'
    if method == 'DELETE' and '{id}' in path:
        return 'delete'
    return 'other'


def find_login_endpoint(endpoints: List[dict], base_url: str = '') -> Optional[dict]:
    for ep in endpoints:
        path = normalize_path(ep.get('url', ''), base_url).lower()
        method = (ep.get('method') or '').upper()
        if method == 'POST' and any(p in path for p in LOGIN_PATTERNS):
            return ep
    return None


def build_login_step(base_url: str = '') -> dict:
    return {
        'name': '0-用户登录',
        'method': 'POST',
        'url': f'{base_url}/api/auth/login/' if base_url else '{{base_url}}/api/auth/login/',
        'headers': [JSON_HEADER],
        'params': {},
        'body': {'type': 'json', 'data': {'username': '{{username}}', 'password': '{{password}}'}},
        'variable_extractors': [
            {'name': 'accessToken', 'type': 'json_path', 'expression': '$.access', 'enabled': True},
        ],
        'assertions': [{'name': '登录成功', 'type': 'status_code', 'expected': 200}],
        'description': '获取 JWT Token，供后续接口鉴权',
    }


def _auth_headers() -> List[dict]:
    return [AUTH_HEADER, JSON_HEADER]


def _status_assertion(name: str, code: int) -> dict:
    return {'name': name, 'type': 'status_code', 'expected': code}


def resource_id_var(resource: str) -> str:
    if resource.endswith('ies'):
        return resource[:-3] + 'yId'
    if resource.endswith('s'):
        return resource[:-1] + 'Id'
    return f'{resource}Id'


def resource_name_var(resource: str) -> str:
    if resource.endswith('ies'):
        return resource[:-3] + 'yName'
    if resource.endswith('s'):
        return resource[:-1] + 'Name'
    return f'{resource}Name'


def build_resource_crud_steps(resource: str, endpoints: List[dict], base_url: str = '') -> List[dict]:
    """为单个资源构建 CRUD 场景步骤（规则引擎）。"""
    classified = {classify_endpoint(ep): ep for ep in endpoints}
    steps: List[dict] = []
    prefix = f'{base_url}/api/{resource}' if base_url else f'{{{{base_url}}}}/api/{resource}'
    id_key = resource_id_var(resource)
    name_key = resource_name_var(resource)
    id_var = f'{{{{{id_key}}}}}'
    name_var = f'{{{{{name_key}}}}}'

    create_ep = classified.get('create')
    list_ep = classified.get('list')
    detail_ep = classified.get('detail')
    update_ep = classified.get('update')
    delete_ep = classified.get('delete')

    if create_ep:
        body = create_ep.get('body') or {'type': 'json', 'data': {}}
        if body.get('type') == 'json':
            data = dict(body.get('data') or {})
            if 'name' in data or resource in ('projects', 'project'):
                data['name'] = data.get('name') or f'Auto_{resource}_${{random_string(6,all,1)}}'
            if 'status' in data:
                data['status'] = data.get('status') or 'active'
            if 'description' in data:
                data['description'] = data.get('description') or '智能场景自动创建'
            body = {'type': 'json', 'data': data}

        steps.append({
            'name': f'创建{resource}',
            'method': 'POST',
            'url': create_ep.get('url') or f'{prefix}/',
            'headers': _auth_headers(),
            'params': create_ep.get('params') or {},
            'body': body,
            'variable_extractors': [
                {'name': name_key, 'type': 'json_path', 'expression': '$.name', 'enabled': True},
            ],
            'assertions': [_status_assertion('创建成功', 201)],
            'description': create_ep.get('description', ''),
            '_source': create_ep,
        })

    if list_ep and create_ep:
        steps.append({
            'name': f'查询{resource}列表获取ID',
            'method': 'GET',
            'url': list_ep.get('url') or f'{prefix}/',
            'headers': _auth_headers(),
            'params': {'search': name_var},
            'body': {'type': 'none', 'data': {}},
            'variable_extractors': [
                {'name': id_key, 'type': 'json_path', 'expression': '$.results[0].id', 'enabled': True},
            ],
            'assertions': [
                _status_assertion('列表查询成功', 200),
                {'name': '找到资源', 'type': 'json_path', 'json_path': '$.results[0].name', 'expected': name_var},
            ],
            'description': '创建接口未返回 id 时，通过列表查询补齐依赖变量',
            '_source': list_ep,
        })
    elif create_ep:
        steps[-1]['variable_extractors'].append(
            {'name': id_key, 'type': 'json_path', 'expression': '$.id', 'enabled': True}
        )

    if detail_ep:
        steps.append({
            'name': f'查询{resource}详情',
            'method': 'GET',
            'url': f'{prefix}/{id_var}/',
            'headers': _auth_headers(),
            'params': detail_ep.get('params') or {},
            'body': {'type': 'none', 'data': {}},
            'variable_extractors': [],
            'assertions': [
                _status_assertion('查询成功', 200),
                {'name': 'ID一致', 'type': 'json_path', 'json_path': '$.id', 'expected': id_var},
            ],
            'description': detail_ep.get('description', ''),
            '_source': detail_ep,
        })

    if update_ep:
        update_body = update_ep.get('body') or {'type': 'json', 'data': {'description': '智能场景已更新'}}
        steps.append({
            'name': f'修改{resource}',
            'method': update_ep.get('method', 'PATCH'),
            'url': f'{prefix}/{id_var}/',
            'headers': _auth_headers(),
            'params': update_ep.get('params') or {},
            'body': update_body,
            'variable_extractors': [],
            'assertions': [_status_assertion('修改成功', 200)],
            'description': update_ep.get('description', ''),
            '_source': update_ep,
        })

    if delete_ep:
        steps.append({
            'name': f'删除{resource}',
            'method': 'DELETE',
            'url': f'{prefix}/{id_var}/',
            'headers': _auth_headers(),
            'params': delete_ep.get('params') or {},
            'body': {'type': 'none', 'data': {}},
            'variable_extractors': [],
            'assertions': [_status_assertion('删除成功', 204)],
            'description': delete_ep.get('description', ''),
            '_source': delete_ep,
        })

    return steps


def ai_enhance_step_body(step: dict, user, record: Optional[AIGenerationRecord] = None) -> dict:
    config = get_ai_config('mock_data', user=user)
    if not config or step.get('method') not in ('POST', 'PUT', 'PATCH'):
        return step

    body = step.get('body') or {}
    if body.get('type') != 'json':
        return step

    prompt = f"""请为以下 API 创建/更新请求生成合理的 JSON 请求体示例。
要求：
1. 只返回 JSON 对象，不要其它文字
2. 字符串可用 ${'{'}random_string(6,all,1){'}'} 或 ${'{'}generate_company_name(){'}'} 等动态函数
3. 保留已有字段语义

接口: {step.get('name')}
方法: {step.get('method')}
URL: {step.get('url')}
现有 body: {json.dumps(body.get('data', {}), ensure_ascii=False)}
描述: {step.get('description', '')}"""

    try:
        result = call_ai_chat(config, prompt, timeout=45)
        match = re.search(r'\{.*\}', result, re.DOTALL)
        if match:
            data = json.loads(match.group())
            step['body'] = {'type': 'json', 'data': data}
            if record:
                _append_log(record, f'AI 造数成功: {step.get("name")}')
    except Exception as exc:
        logger.warning('AI 造数失败: %s', exc)
        if record:
            _append_log(record, f'AI 造数跳过 {step.get("name")}: {exc}')
    return step


def save_scenario_to_project(
    *,
    project: ApiProject,
    user,
    scenario_name: str,
    steps: List[dict],
    tag: str = '智能生成',
    environment: Optional[Environment] = None,
    collection_id: Optional[int] = None,
) -> Tuple[Optional[TestSuite], List[int]]:
    if collection_id:
        collection = ApiCollection.objects.get(id=collection_id, project=project)
    else:
        collection, _ = ApiCollection.objects.get_or_create(
            project=project,
            name=tag,
            parent=None,
            defaults={'description': '智能场景生成', 'order': 0},
        )

    request_ids: List[int] = []
    for index, step in enumerate(steps):
        api_request = ApiRequest.objects.create(
            collection=collection,
            name=step.get('name', f'步骤{index + 1}'),
            description=step.get('description', ''),
            method=step.get('method', 'GET'),
            url=step.get('url', ''),
            headers=step.get('headers') or [],
            params=step.get('params') or {},
            body=step.get('body') or {},
            auth={},
            variable_extractors=step.get('variable_extractors') or [],
            assertions=step.get('assertions') or [],
            order=index + 1,
            created_by=user,
        )
        request_ids.append(api_request.id)

    suite_name = (scenario_name or '').strip()
    if not suite_name:
        return None, request_ids

    suite = TestSuite.objects.create(
        project=project,
        name=suite_name,
        description='智能场景自动生成，含依赖变量与断言',
        environment=environment,
        created_by=user,
    )
    for order, request_id in enumerate(request_ids):
        TestSuiteRequest.objects.create(
            test_suite=suite,
            request_id=request_id,
            order=order + 1,
            enabled=True,
            assertions=[],
        )
    return suite, request_ids


def generate_scenarios_from_swagger(
    *,
    user,
    project: ApiProject,
    swagger_content: str = '',
    swagger_url: str = '',
    base_url: str = '',
    use_ai: bool = True,
    source_name: str = '',
    resource_filter: Optional[List[str]] = None,
) -> AIGenerationRecord:
    from .swagger_service import fetch_swagger_from_url

    record = AIGenerationRecord.objects.create(
        name=source_name or '智能场景生成',
        task_type='scenario_generate',
        status='running',
        source_type='swagger_url' if swagger_url else 'swagger_file',
        project=project,
        source_url=swagger_url or '',
        use_ai=use_ai,
        created_by=user,
    )
    _append_log(record, '开始智能场景分析')

    try:
        if swagger_url and not swagger_content:
            swagger_content = fetch_swagger_from_url(swagger_url)

        spec, endpoints, doc_title = parse_swagger_endpoints(swagger_content, base_url)
        resolved_base = base_url or ''
        if not resolved_base:
            host = spec.get('host', '')
            if host:
                scheme = (spec.get('schemes') or ['http'])[0]
                resolved_base = f'{scheme}://{host}{(spec.get("basePath") or "")}'.rstrip('/')

        groups = group_endpoints_by_resource(endpoints, resolved_base)
        if resource_filter:
            groups = {k: v for k, v in groups.items() if k in resource_filter}

        login_ep = find_login_endpoint(endpoints, resolved_base)
        scenarios_built = 0
        all_request_ids: List[int] = []
        suite_ids: List[int] = []

        env = Environment.objects.filter(project=project, is_active=True).first()

        for resource, eps in groups.items():
            kinds = {classify_endpoint(ep) for ep in eps}
            if 'create' not in kinds and 'detail' not in kinds and 'list' not in kinds:
                _append_log(record, f'跳过资源 {resource}：未识别到可编排 CRUD 步骤')
                continue

            steps: List[dict] = []
            if login_ep or any('auth' in normalize_path(ep.get('url', '')) for ep in endpoints):
                steps.append(build_login_step(resolved_base))

            steps.extend(build_resource_crud_steps(resource, eps, resolved_base))

            if len(steps) <= (1 if login_ep else 0):
                continue

            if use_ai:
                for step in steps:
                    if step.get('method') in ('POST', 'PUT', 'PATCH'):
                        ai_enhance_step_body(step, user, record)

            suite, ids = save_scenario_to_project(
                project=project,
                user=user,
                scenario_name=f'{doc_title}-{resource} CRUD场景',
                steps=steps,
                tag=f'智能生成-{resource}',
                environment=env,
            )
            scenarios_built += 1
            all_request_ids.extend(ids)
            suite_ids.append(suite.id)
            _append_log(record, f'生成场景: {suite.name} ({len(steps)} 步)')

        record.source_name = source_name or doc_title
        record.total_count = scenarios_built
        record.success_count = scenarios_built
        record.generated_request_ids = all_request_ids
        record.result_summary = {
            'doc_title': doc_title,
            'suite_ids': suite_ids,
            'resources': list(groups.keys()),
        }
        record.status = 'success' if scenarios_built else 'failed'
        if not scenarios_built:
            record.error_message = '未识别到可生成的 CRUD 场景，请检查文档或使用流量录制'
        record.completed_at = timezone.now()
        record.save()
        _append_log(record, f'完成，共生成 {scenarios_built} 个场景')
        return record
    except Exception as exc:
        record.status = 'failed'
        record.error_message = str(exc)
        record.completed_at = timezone.now()
        record.save()
        _append_log(record, f'失败: {exc}')
        raise


def generate_builtin_project_scenario(*, user, project: ApiProject, base_url: str = 'http://127.0.0.1:8000') -> TestSuite:
    """基于本平台 /api/projects 内置生成标准 CRUD 场景。"""
    base = base_url.rstrip('/')
    steps = [
        build_login_step(base_url),
        {
            'name': '创建项目',
            'method': 'POST',
            'url': f'{base}/api/projects/',
            'headers': _auth_headers(),
            'params': {},
            'body': {
                'type': 'json',
                'data': {
                    'name': 'AutoProject_${random_string(6,all,1)}',
                    'description': '智能场景自动创建',
                    'status': 'active',
                },
            },
            'variable_extractors': [{'name': 'projectName', 'type': 'json_path', 'expression': '$.name', 'enabled': True}],
            'assertions': [_status_assertion('创建成功', 201)],
            'description': '创建测试项目',
        },
        {
            'name': '查询项目列表获取ID',
            'method': 'GET',
            'url': f'{base}/api/projects/',
            'headers': _auth_headers(),
            'params': {'search': '{{projectName}}'},
            'body': {'type': 'none', 'data': {}},
            'variable_extractors': [{'name': 'projectId', 'type': 'json_path', 'expression': '$.results[0].id', 'enabled': True}],
            'assertions': [_status_assertion('列表成功', 200)],
            'description': '补齐 projectId 依赖',
        },
        {
            'name': '查询项目详情',
            'method': 'GET',
            'url': f'{base}/api/projects/{{{{projectId}}}}/',
            'headers': _auth_headers(),
            'params': {},
            'body': {'type': 'none', 'data': {}},
            'variable_extractors': [],
            'assertions': [
                _status_assertion('查询成功', 200),
                {'name': 'ID一致', 'type': 'json_path', 'json_path': '$.id', 'expected': '{{projectId}}'},
            ],
            'description': '验证详情',
        },
        {
            'name': '修改项目',
            'method': 'PATCH',
            'url': f'{base}/api/projects/{{{{projectId}}}}/',
            'headers': _auth_headers(),
            'params': {},
            'body': {'type': 'json', 'data': {'description': '智能场景已更新', 'status': 'active'}},
            'variable_extractors': [],
            'assertions': [_status_assertion('修改成功', 200)],
            'description': '更新项目',
        },
        {
            'name': '删除项目',
            'method': 'DELETE',
            'url': f'{base}/api/projects/{{{{projectId}}}}/',
            'headers': _auth_headers(),
            'params': {},
            'body': {'type': 'none', 'data': {}},
            'variable_extractors': [],
            'assertions': [_status_assertion('删除成功', 204)],
            'description': '清理数据',
        },
    ]

    env, _ = Environment.objects.get_or_create(
        name='智能场景环境',
        scope='LOCAL',
        project=project,
        defaults={
            'variables': {'base_url': base_url, 'username': 'admin', 'password': 'admin123'},
            'is_active': True,
            'created_by': user,
        },
    )

    suite, _ = save_scenario_to_project(
        project=project,
        user=user,
        scenario_name='平台项目CRUD智能场景',
        steps=steps,
        tag='智能生成-项目管理',
        environment=env,
    )
    return suite
