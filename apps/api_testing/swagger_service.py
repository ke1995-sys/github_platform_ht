"""
Swagger/OpenAPI 解析与接口生成服务
"""
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests

logger = logging.getLogger(__name__)

HTTP_METHODS = {'get', 'post', 'put', 'delete', 'patch', 'head', 'options'}


def _load_spec(content: str) -> dict:
    content = content.strip()
    if not content:
        raise ValueError('文档内容为空')

    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass

    try:
        import yaml
        return yaml.safe_load(content)
    except ImportError:
        raise ValueError('YAML 格式需要安装 pyyaml，请上传 JSON 格式的 Swagger/OpenAPI 文档')
    except Exception as exc:
        raise ValueError(f'无法解析文档: {exc}') from exc


def fetch_swagger_from_url(url: str, timeout: int = 30) -> str:
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    return response.text


def _resolve_base_url(spec: dict, override: str = '') -> str:
    if override:
        return override.rstrip('/')

    if 'openapi' in spec:
        servers = spec.get('servers') or []
        if servers:
            return str(servers[0].get('url', '')).rstrip('/')
        return ''

    scheme = (spec.get('schemes') or ['https'])[0]
    host = spec.get('host', '')
    base_path = spec.get('basePath', '') or ''
    if host:
        return f'{scheme}://{host}{base_path}'.rstrip('/')
    return base_path.rstrip('/') or ''


def _schema_to_example(schema: dict, spec: dict = None, _visited: Optional[set] = None, _depth: int = 0) -> Any:
    if not schema or _depth > 8:
        return {}

    if '$ref' in schema and spec:
        ref = schema['$ref']
        if _visited is None:
            _visited = set()
        if ref in _visited:
            return {}
        _visited.add(ref)
        if ref.startswith('#/'):
            parts = ref[2:].split('/')
            node = spec
            for part in parts:
                node = node.get(part, {})
            return _schema_to_example(node, spec, _visited, _depth + 1)
        return {}

    if 'example' in schema:
        return schema['example']
    if 'default' in schema:
        return schema['default']

    schema_type = schema.get('type')
    if schema_type == 'object':
        result = {}
        for key, prop in (schema.get('properties') or {}).items():
            result[key] = _schema_to_example(prop, spec, _visited, _depth + 1)
        return result
    if schema_type == 'array':
        items = schema.get('items') or {}
        return [_schema_to_example(items, spec, _visited, _depth + 1)]
    if schema_type == 'string':
        return schema.get('example', '')
    if schema_type == 'integer':
        return schema.get('example', 0)
    if schema_type == 'number':
        return schema.get('example', 0)
    if schema_type == 'boolean':
        return schema.get('example', False)
    return {}


def _build_headers_from_parameters(parameters: List[dict]) -> List[dict]:
    headers = []
    for param in parameters or []:
        if param.get('in') != 'header':
            continue
        headers.append({
            'key': param.get('name', ''),
            'value': str(param.get('default', param.get('example', ''))),
            'description': param.get('description', ''),
            'enabled': not param.get('deprecated', False),
            'type': 'text',
        })
    return headers


def _build_params_from_parameters(parameters: List[dict]) -> dict:
    params = {}
    for param in parameters or []:
        if param.get('in') not in ('query', 'path'):
            continue
        name = param.get('name', '')
        if not name:
            continue
        default = param.get('default', param.get('example', ''))
        params[name] = '' if default is None else str(default)
    return params


def _build_body_oas3(operation: dict, spec: dict) -> dict:
    request_body = operation.get('requestBody')
    if not request_body:
        return {}

    content = request_body.get('content') or {}
    if 'application/json' in content:
        schema = content['application/json'].get('schema', {})
        example = content['application/json'].get('example')
        data = example if example is not None else _schema_to_example(schema, spec)
        return {'type': 'json', 'data': data or {}}

    for content_type, content_def in content.items():
        schema = content_def.get('schema', {})
        example = content_def.get('example')
        data = example if example is not None else _schema_to_example(schema, spec)
        if 'json' in content_type:
            return {'type': 'json', 'data': data or {}}
        return {'type': 'raw', 'data': json.dumps(data, ensure_ascii=False) if data else ''}
    return {}


def _build_body_swagger2(operation: dict, spec: dict) -> dict:
    for param in operation.get('parameters') or []:
        if param.get('in') == 'body':
            schema = param.get('schema', {})
            return {'type': 'json', 'data': _schema_to_example(schema, spec) or {}}
    return {}


def _extract_oas3_endpoints(spec: dict, base_url: str) -> List[dict]:
    endpoints = []
    paths = spec.get('paths') or {}

    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        for method, operation in path_item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue

            method_upper = method.upper()
            tags = operation.get('tags') or ['默认分组']
            tag = tags[0] if tags else '默认分组'
            summary = operation.get('summary') or operation.get('operationId') or f'{method_upper} {path}'
            description = operation.get('description', '')

            parameters = list(path_item.get('parameters') or []) + list(operation.get('parameters') or [])
            headers = _build_headers_from_parameters(parameters)
            params = _build_params_from_parameters(parameters)
            body = _build_body_oas3(operation, spec)

            full_url = f'{base_url}{path}' if base_url else path
            endpoints.append({
                'name': summary,
                'description': description,
                'method': method_upper,
                'url': full_url,
                'tag': tag,
                'headers': headers,
                'params': params,
                'body': body,
                'request_type': 'HTTP',
                'assertions': [],
            })
    return endpoints


def _extract_swagger2_endpoints(spec: dict, base_url: str) -> List[dict]:
    endpoints = []
    paths = spec.get('paths') or {}

    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        for method, operation in path_item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue

            method_upper = method.upper()
            tags = operation.get('tags') or ['默认分组']
            tag = tags[0] if tags else '默认分组'
            summary = operation.get('summary') or operation.get('operationId') or f'{method_upper} {path}'
            description = operation.get('description', '')

            parameters = list(path_item.get('parameters') or []) + list(operation.get('parameters') or [])
            headers = _build_headers_from_parameters(parameters)
            params = _build_params_from_parameters(parameters)
            body = _build_body_swagger2(operation, spec)

            full_url = f'{base_url}{path}' if base_url else path
            endpoints.append({
                'name': summary,
                'description': description,
                'method': method_upper,
                'url': full_url,
                'tag': tag,
                'headers': headers,
                'params': params,
                'body': body,
                'request_type': 'HTTP',
                'assertions': [],
            })
    return endpoints


def parse_swagger_endpoints(content: str, base_url_override: str = '') -> Tuple[dict, List[dict], str]:
    spec = _load_spec(content)
    base_url = _resolve_base_url(spec, base_url_override)

    if 'openapi' in spec:
        endpoints = _extract_oas3_endpoints(spec, base_url)
        doc_title = (spec.get('info') or {}).get('title', 'OpenAPI')
    elif 'swagger' in spec:
        endpoints = _extract_swagger2_endpoints(spec, base_url)
        doc_title = (spec.get('info') or {}).get('title', 'Swagger')
    else:
        raise ValueError('不支持的文档格式，请提供 OpenAPI 3.0 或 Swagger 2.0 文档')

    return spec, endpoints, doc_title


def call_ai_chat(config, prompt: str, timeout: int = 60, max_tokens: int = None) -> str:
    headers = {
        'Authorization': f'Bearer {config.api_key}',
        'Content-Type': 'application/json',
    }
    ai_data = {
        'model': config.model_name,
        'messages': [{'role': 'user', 'content': prompt}],
        'max_tokens': max_tokens if max_tokens is not None else config.max_tokens,
        'temperature': config.temperature,
    }
    response = requests.post(
        f"{config.base_url.rstrip('/')}/chat/completions",
        headers=headers,
        json=ai_data,
        timeout=timeout,
        proxies={'http': None, 'https': None},
    )
    if response.status_code != 200:
        raise RuntimeError(f'AI服务调用失败: {response.status_code} - {response.text}')
    result = response.json()
    return result['choices'][0]['message']['content']


def build_documentation_prompt(api_request) -> str:
    request_data = {
        'method': api_request.method,
        'url': api_request.url,
        'headers': api_request.headers,
        'params': api_request.params,
        'body': api_request.body,
        'description': api_request.description,
        'name': api_request.name,
    }
    return f"""请根据以下API请求信息，生成详细的API文档：

接口名称: {request_data['name']}
请求方法: {request_data['method']}
请求URL: {request_data['url']}
请求头: {json.dumps(request_data['headers'], ensure_ascii=False)}
URL参数: {json.dumps(request_data['params'], ensure_ascii=False)}
请求体: {json.dumps(request_data['body'], ensure_ascii=False)}
描述: {request_data['description']}

请生成包含以下内容的API文档：
1. 接口概述
2. 请求参数说明（包括路径参数、查询参数、请求头、请求体）
3. 响应示例
4. 错误码说明

请以Markdown格式返回文档内容。"""


def build_enhance_endpoint_prompt(endpoint: dict) -> str:
    return f"""请根据以下API接口信息，补全接口描述和参数说明，返回JSON格式（只返回JSON，不要其他内容）：
{{
  "description": "接口详细描述",
  "params_descriptions": {{"参数名": "参数说明"}},
  "header_descriptions": {{"请求头名": "请求头说明"}},
  "body_example": {{}}
}}

接口信息：
名称: {endpoint.get('name')}
方法: {endpoint.get('method')}
URL: {endpoint.get('url')}
现有描述: {endpoint.get('description', '')}
参数: {json.dumps(endpoint.get('params', {}), ensure_ascii=False)}
请求头: {json.dumps(endpoint.get('headers', []), ensure_ascii=False)}
请求体: {json.dumps(endpoint.get('body', {}), ensure_ascii=False)}"""


def apply_ai_enhancement(endpoint: dict, ai_result: str) -> dict:
    try:
        match = re.search(r'\{.*\}', ai_result, re.DOTALL)
        if not match:
            return endpoint
        data = json.loads(match.group())
        if data.get('description'):
            endpoint['description'] = data['description']
        if data.get('body_example') and endpoint.get('body', {}).get('type') == 'json':
            endpoint['body']['data'] = data['body_example']
        for header in endpoint.get('headers', []):
            key = header.get('key')
            if key and data.get('header_descriptions', {}).get(key):
                header['description'] = data['header_descriptions'][key]
    except Exception as exc:
        logger.warning('AI增强解析失败: %s', exc)
    return endpoint


def _infer_json_schema(value: Any, _depth: int = 0) -> dict:
    if _depth > 6:
        return {'type': 'string'}
    if isinstance(value, bool):
        return {'type': 'boolean'}
    if isinstance(value, int):
        return {'type': 'integer'}
    if isinstance(value, float):
        return {'type': 'number'}
    if isinstance(value, list):
        items = _infer_json_schema(value[0], _depth + 1) if value else {}
        return {'type': 'array', 'items': items or {'type': 'string'}}
    if isinstance(value, dict):
        properties = {k: _infer_json_schema(v, _depth + 1) for k, v in value.items()}
        return {'type': 'object', 'properties': properties}
    return {'type': 'string'}


def _normalize_header_items(headers) -> List[dict]:
    if isinstance(headers, list):
        return [
            h for h in headers
            if isinstance(h, dict) and h.get('key') and h.get('enabled', True) is not False
        ]
    if isinstance(headers, dict):
        return [{'key': k, 'value': v, 'enabled': True} for k, v in headers.items() if k]
    return []


def _normalize_param_items(params) -> List[tuple]:
    items = []
    if isinstance(params, list):
        for item in params:
            if not isinstance(item, dict) or not item.get('key') or item.get('enabled') is False:
                continue
            items.append((item['key'], item.get('value', '')))
    elif isinstance(params, dict):
        for key, value in params.items():
            if key:
                items.append((key, value))
    return items


def _split_request_url(url: str) -> Tuple[str, str]:
    raw = (url or '').strip()
    if not raw:
        return '', '/'
    try:
        parsed = urlparse(raw)
        server = f'{parsed.scheme}://{parsed.netloc}' if parsed.scheme and parsed.netloc else ''
        path = parsed.path or '/'
        if not path.startswith('/'):
            path = f'/{path}'
        return server.rstrip('/'), path
    except Exception:
        return '', raw if raw.startswith('/') else f'/{raw}'


def _api_request_to_openapi_operation(api_request) -> Tuple[str, str, dict, Optional[str]]:
    server, path = _split_request_url(api_request.url)
    method = (api_request.method or 'GET').lower()
    if method not in HTTP_METHODS:
        method = 'get'

    parameters = []
    for header in _normalize_header_items(api_request.headers):
        param = {
            'name': header['key'],
            'in': 'header',
            'schema': {'type': 'string'},
        }
        value = header.get('value')
        if value not in (None, ''):
            param['example'] = str(value)
        parameters.append(param)

    for key, value in _normalize_param_items(api_request.params):
        param = {
            'name': key,
            'in': 'query',
            'schema': {'type': 'string'},
        }
        if value not in (None, ''):
            param['example'] = str(value)
        parameters.append(param)

    tag = api_request.collection.name if getattr(api_request, 'collection', None) else '默认分组'
    operation = {
        'summary': api_request.name or f'{method.upper()} {path}',
        'operationId': f'request_{api_request.id}',
        'tags': [tag],
        'parameters': parameters,
    }
    if api_request.description:
        operation['description'] = api_request.description

    body = api_request.body or {}
    body_type = body.get('type')
    if body_type == 'json' and body.get('data') is not None:
        data = body.get('data')
        operation['requestBody'] = {
            'required': True,
            'content': {
                'application/json': {
                    'schema': _infer_json_schema(data),
                    'example': data,
                }
            },
        }
    elif body_type == 'raw' and body.get('data'):
        operation['requestBody'] = {
            'content': {
                'text/plain': {
                    'schema': {'type': 'string'},
                    'example': str(body.get('data')),
                }
            }
        }
    elif body_type in ('form-data', 'x-www-form-urlencoded'):
        media_type = (
            'multipart/form-data' if body_type == 'form-data'
            else 'application/x-www-form-urlencoded'
        )
        properties = {}
        examples = {}
        for item in body.get('data') or []:
            if not isinstance(item, dict) or not item.get('key') or item.get('enabled') is False:
                continue
            properties[item['key']] = {'type': 'string'}
            examples[item['key']] = str(item.get('value', ''))
        if properties:
            operation['requestBody'] = {
                'content': {
                    media_type: {
                        'schema': {'type': 'object', 'properties': properties},
                        'example': examples,
                    }
                }
            }

    return server, path, method, operation


def export_requests_to_openapi(
    *,
    title: str,
    requests: List,
    description: str = '',
) -> Tuple[dict, List[str]]:
    """将平台内已保存的接口导出为 OpenAPI 3.0 文档。"""
    if not requests:
        raise ValueError('没有可导出的接口')

    paths: Dict[str, dict] = {}
    tags_map: Dict[str, dict] = {}
    servers: List[str] = []
    warnings: List[str] = []

    for api_request in requests:
        if getattr(api_request, 'request_type', 'HTTP') == 'WEBSOCKET':
            warnings.append(f'{api_request.name}: WebSocket 接口已跳过')
            continue

        server, path, method, operation = _api_request_to_openapi_operation(api_request)
        if server and server not in servers:
            servers.append(server)

        for tag in operation.get('tags') or ['默认分组']:
            tags_map.setdefault(tag, {'name': tag})

        existing = paths.get(path, {}).get(method)
        if existing:
            warnings.append(
                f'{api_request.name}: 与 {existing.get("summary", "其他接口")} 路径/方法重复 ({method.upper()} {path})，后者已覆盖前者'
            )
        paths.setdefault(path, {})[method] = operation

    info = {
        'title': title or 'API Export',
        'version': '1.0.0',
    }
    if description:
        info['description'] = description

    spec: Dict[str, Any] = {
        'openapi': '3.0.3',
        'info': info,
        'paths': paths,
    }
    if servers:
        spec['servers'] = [{'url': servers[0]}]
        if len(servers) > 1:
            warnings.append(f'检测到多个服务地址，仅使用第一个: {servers[0]}')
    if tags_map:
        spec['tags'] = list(tags_map.values())

    return spec, warnings
