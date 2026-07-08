"""
AI 接口生成业务逻辑
"""
import json
import logging
from typing import Dict, List, Optional, Tuple

from django.utils import timezone

from .ai_helpers import get_ai_config
from .models import ApiCollection, ApiProject, ApiRequest, AIGenerationRecord
from .swagger_service import (
    apply_ai_enhancement,
    build_documentation_prompt,
    build_enhance_endpoint_prompt,
    call_ai_chat,
    fetch_swagger_from_url,
    parse_swagger_endpoints,
)

logger = logging.getLogger(__name__)


def _append_log(record: AIGenerationRecord, message: str):
    timestamp = timezone.now().strftime('%Y-%m-%d %H:%M:%S')
    record.logs = (record.logs or '') + f'[{timestamp}] {message}\n'
    record.save(update_fields=['logs', 'updated_at'])


def _get_or_create_collection(project: ApiProject, tag: str, cache: Dict[str, ApiCollection]) -> ApiCollection:
    if tag in cache:
        return cache[tag]

    collection = ApiCollection.objects.filter(project=project, name=tag, parent=None).first()
    if not collection:
        collection = ApiCollection.objects.create(
            project=project,
            name=tag,
            description=f'从 Swagger 导入的分组: {tag}',
            order=ApiCollection.objects.filter(project=project).count(),
        )
    cache[tag] = collection
    return collection


def _create_api_request(
    endpoint: dict,
    collection: ApiCollection,
    user,
    order: int,
) -> ApiRequest:
    body = endpoint.get('body') or {}
    if not body:
        body = {}

    return ApiRequest.objects.create(
        collection=collection,
        name=endpoint.get('name', '未命名接口')[:200],
        description=endpoint.get('description', ''),
        request_type=endpoint.get('request_type', 'HTTP'),
        method=endpoint.get('method', 'GET'),
        url=endpoint.get('url', ''),
        headers=endpoint.get('headers') or [],
        params=endpoint.get('params') or {},
        body=body,
        auth={},
        pre_request_script='',
        post_request_script='',
        variable_extractors=endpoint.get('variable_extractors') or [],
        assertions=endpoint.get('assertions') or [],
        order=order,
        created_by=user,
    )


def create_requests_from_endpoints(
    endpoints: List[dict],
    project: ApiProject,
    user,
    use_ai: bool = False,
    record: Optional[AIGenerationRecord] = None,
) -> Tuple[List[int], List[str]]:
    ai_config = None
    if use_ai:
        ai_config = get_ai_config('description', user=user)
        if record and not ai_config:
            _append_log(record, '警告: 未找到AI配置，将跳过AI增强')

    collection_cache: Dict[str, ApiCollection] = {}
    created_ids: List[int] = []
    errors: List[str] = []

    for index, endpoint in enumerate(endpoints):
        try:
            if use_ai and ai_config:
                if record:
                    _append_log(record, f'AI增强: {endpoint.get("name")}')
                try:
                    ai_result = call_ai_chat(ai_config, build_enhance_endpoint_prompt(endpoint))
                    endpoint = apply_ai_enhancement(endpoint, ai_result)
                except Exception as exc:
                    errors.append(f'{endpoint.get("name")}: AI增强失败 - {exc}')
                    if record:
                        _append_log(record, f'AI增强失败: {endpoint.get("name")} - {exc}')

            tag = endpoint.get('tag') or '默认分组'
            collection = _get_or_create_collection(project, tag, collection_cache)
            api_request = _create_api_request(endpoint, collection, user, index)
            created_ids.append(api_request.id)
            if record:
                _append_log(record, f'创建接口成功: {api_request.name} (ID: {api_request.id})')
        except Exception as exc:
            msg = f'{endpoint.get("name", "未知接口")}: {exc}'
            errors.append(msg)
            if record:
                _append_log(record, f'创建失败: {msg}')

    return created_ids, errors


def run_swagger_import(
    *,
    user,
    project: ApiProject,
    swagger_content: str = '',
    swagger_url: str = '',
    base_url: str = '',
    use_ai: bool = False,
    source_type: str = 'swagger_file',
    source_name: str = '',
) -> AIGenerationRecord:
    task_type = 'swagger_ai_generate' if use_ai else 'swagger_import'
    record = AIGenerationRecord.objects.create(
        name=source_name or 'Swagger导入任务',
        task_type=task_type,
        status='running',
        source_type=source_type,
        project=project,
        source_name=source_name,
        source_url=swagger_url or '',
        use_ai=use_ai,
        created_by=user,
    )
    _append_log(record, '开始解析 Swagger/OpenAPI 文档')

    try:
        if swagger_url and not swagger_content:
            _append_log(record, f'从URL获取文档: {swagger_url}')
            swagger_content = fetch_swagger_from_url(swagger_url)

        spec, endpoints, doc_title = parse_swagger_endpoints(swagger_content, base_url)
        record.source_name = source_name or doc_title
        record.total_count = len(endpoints)
        record.save(update_fields=['source_name', 'total_count', 'updated_at'])
        _append_log(record, f'解析完成，共 {len(endpoints)} 个接口')

        created_ids, errors = create_requests_from_endpoints(
            endpoints, project, user, use_ai=use_ai, record=record
        )

        record.generated_request_ids = created_ids
        record.success_count = len(created_ids)
        record.failed_count = len(errors)
        record.result_summary = {
            'doc_title': doc_title,
            'errors': errors[:20],
            'openapi_version': spec.get('openapi') or spec.get('swagger'),
        }

        if created_ids and errors:
            record.status = 'partial'
        elif created_ids:
            record.status = 'success'
        else:
            record.status = 'failed'
            record.error_message = '; '.join(errors[:5]) or '未生成任何接口'

        record.completed_at = timezone.now()
        record.save()
        _append_log(record, f'任务完成: 成功 {record.success_count}, 失败 {record.failed_count}')
        return record
    except Exception as exc:
        record.status = 'failed'
        record.error_message = str(exc)
        record.completed_at = timezone.now()
        record.save()
        _append_log(record, f'任务失败: {exc}')
        raise


def _collect_collection_ids(collection_id: int, include_children: bool = False) -> List[int]:
    ids = [collection_id]
    if not include_children:
        return ids
    queue = [collection_id]
    while queue:
        parent_id = queue.pop(0)
        for child_id in ApiCollection.objects.filter(parent_id=parent_id).values_list('id', flat=True):
            ids.append(child_id)
            queue.append(child_id)
    return ids


def _requests_in_collections(collection_ids: List[int]) -> List[ApiRequest]:
    return list(
        ApiRequest.objects.filter(collection_id__in=collection_ids)
        .select_related('collection', 'collection__project')
        .order_by('collection__order', 'collection_id', 'order', 'created_at')
    )


def _generate_request_documentation(config, api_request: ApiRequest) -> str:
    prompt = build_documentation_prompt(api_request)
    return call_ai_chat(config, prompt, timeout=90)


def run_documentation_generate(*, user, api_request: ApiRequest) -> AIGenerationRecord:
    record = AIGenerationRecord.objects.create(
        name=f'文档生成 - {api_request.name}',
        task_type='doc_generate',
        status='running',
        source_type='single_request',
        project=api_request.collection.project if api_request.collection else None,
        api_request=api_request,
        source_name=api_request.name,
        total_count=1,
        created_by=user,
    )
    _append_log(record, f'开始为接口生成文档: {api_request.name}')

    try:
        config = get_ai_config('doc_extractor', user=user)
        if not config:
            raise ValueError('未找到可用的API文档提取AI配置，请先在AI服务配置中添加')

        documentation = _generate_request_documentation(config, api_request)

        record.documentation = documentation
        record.generated_request_ids = [api_request.id]
        record.success_count = 1
        record.status = 'success'
        record.completed_at = timezone.now()
        record.result_summary = {'request_id': api_request.id, 'request_name': api_request.name}
        record.save()
        _append_log(record, '文档生成成功')
        return record
    except Exception as exc:
        record.status = 'failed'
        record.failed_count = 1
        record.error_message = str(exc)
        record.completed_at = timezone.now()
        record.save()
        _append_log(record, f'文档生成失败: {exc}')
        raise


def run_collection_documentation_generate(
    *,
    user,
    collection: ApiCollection,
    include_children: bool = False,
) -> AIGenerationRecord:
    """为集合（可选含子集合）下所有接口批量生成并合并 Markdown 文档。"""
    collection_ids = _collect_collection_ids(collection.id, include_children)
    requests = _requests_in_collections(collection_ids)
    if not requests:
        raise ValueError('该集合下没有可生成文档的接口')

    scope_label = '含子集合' if include_children else '本集合'
    record = AIGenerationRecord.objects.create(
        name=f'文档生成 - {collection.name}（{scope_label}）',
        task_type='doc_generate',
        status='running',
        source_type='single_request',
        project=collection.project,
        source_name=collection.name,
        total_count=len(requests),
        created_by=user,
    )
    _append_log(record, f'开始为集合「{collection.name}」生成文档，范围：{scope_label}，共 {len(requests)} 个接口')

    try:
        config = get_ai_config('doc_extractor', user=user)
        if not config:
            raise ValueError('未找到可用的API文档提取AI配置，请先在AI服务配置中添加')

        parts = [
            f'# {collection.name} API 文档\n\n',
            f'> 范围：{scope_label}，共 {len(requests)} 个接口\n\n',
        ]
        success_ids: List[int] = []
        errors: List[str] = []
        current_collection_name = None

        for api_request in requests:
            coll_name = api_request.collection.name if api_request.collection else '未分类'
            if coll_name != current_collection_name:
                current_collection_name = coll_name
                parts.append(f'\n## 集合：{coll_name}\n\n')
            try:
                documentation = _generate_request_documentation(config, api_request)
                parts.append(f'### {api_request.name}\n\n{documentation}\n\n---\n\n')
                success_ids.append(api_request.id)
                _append_log(record, f'✓ {api_request.name}')
            except Exception as exc:
                errors.append(f'{api_request.name}: {exc}')
                _append_log(record, f'✗ {api_request.name}: {exc}')

        if not success_ids:
            raise ValueError('所有接口文档生成均失败')

        record.documentation = ''.join(parts)
        record.generated_request_ids = success_ids
        record.success_count = len(success_ids)
        record.failed_count = len(errors)
        record.status = 'partial' if errors else 'success'
        record.completed_at = timezone.now()
        record.result_summary = {
            'collection_id': collection.id,
            'collection_name': collection.name,
            'include_children': include_children,
            'errors': errors[:20],
        }
        if errors:
            record.error_message = '; '.join(errors[:5])
        record.save()
        _append_log(record, f'文档生成完成: 成功 {len(success_ids)}, 失败 {len(errors)}')
        return record
    except Exception as exc:
        record.status = 'failed'
        record.failed_count = record.total_count
        record.error_message = str(exc)
        record.completed_at = timezone.now()
        record.save()
        _append_log(record, f'文档生成失败: {exc}')
        raise
