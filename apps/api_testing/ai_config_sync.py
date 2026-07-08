"""从平台其它模块同步 AI 配置到接口测试"""
from typing import Dict, List

from apps.requirement_analysis.models import AIModelConfig

from .models import AIServiceConfig

API_TESTING_ROLES: List[Dict[str, str]] = [
    {'role': 'description', 'name': '参数描述补全', 'temperature': 0.5},
    {'role': 'mock_data', 'name': '模拟数据生成', 'temperature': 0.8},
    {'role': 'doc_extractor', 'name': 'API文档提取', 'temperature': 0.3},
    {'role': 'naming', 'name': '参数命名规范化', 'temperature': 0.2},
]

SERVICE_TYPE_MAP = {
    'deepseek': 'deepseek',
    'qwen': 'qwen',
    'siliconflow': 'siliconflow',
    'zhipu': 'other',
    'xiaomi': 'other',
    'xiaomi_coding_plan': 'other',
    'other': 'other',
}


def _pick_source_config(user):
    """优先使用 AI 智能模式（browser_use_text），避免误同步 writer/reviewer 的配置。"""
    qs = AIModelConfig.objects.filter(is_active=True)
    if user is not None:
        own = qs.filter(created_by=user)
        browser = own.filter(role='browser_use_text').order_by('-updated_at').first()
        if browser:
            return browser
        return own.order_by('-updated_at').first()
    browser = qs.filter(role='browser_use_text').order_by('-updated_at').first()
    if browser:
        return browser
    return qs.order_by('-updated_at').first()


def sync_ai_configs_from_platform(user, activate: bool = True) -> List[AIServiceConfig]:
    """将需求分析等模块已配置的 AI 模型同步为接口测试的 4 种角色配置。"""
    source = _pick_source_config(user)
    if not source:
        raise ValueError('未找到平台 AI 模型配置，请先在「需求分析」或「UI 自动化」中配置 AI 模型')

    if not source.api_key:
        raise ValueError('平台 AI 配置缺少 API Key，无法同步')

    service_type = SERVICE_TYPE_MAP.get(source.model_type, 'other')
    created: List[AIServiceConfig] = []

    for item in API_TESTING_ROLES:
        config, _ = AIServiceConfig.objects.update_or_create(
            created_by=user,
            role=item['role'],
            defaults={
                'name': f'{source.name}-{item["name"]}',
                'service_type': service_type,
                'api_key': source.api_key,
                'base_url': str(source.base_url).rstrip('/'),
                'model_name': source.model_name,
                'max_tokens': source.max_tokens or 4096,
                'temperature': item['temperature'],
                'is_active': False,
            },
        )
        created.append(config)

    if activate:
        for config in created:
            AIServiceConfig.objects.filter(
                created_by=user, role=config.role
            ).exclude(id=config.id).update(is_active=False)
            config.is_active = True
            config.save(update_fields=['is_active', 'updated_at'])

    return created
