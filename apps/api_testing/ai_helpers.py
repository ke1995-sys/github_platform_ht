"""API 测试 AI 配置辅助"""
from typing import List, Optional

from .models import AIServiceConfig

ROLE_FALLBACKS = {
    'description': ['doc_extractor'],
    'mock_data': ['description', 'doc_extractor'],
    'doc_extractor': ['description'],
    'naming': ['description', 'doc_extractor'],
    'scenario': ['mock_data', 'description', 'doc_extractor'],
}


def get_ai_config(role: str, user=None, fallback: bool = True) -> Optional[AIServiceConfig]:
    """按角色获取启用的 AI 配置，支持回退到其它角色。"""
    roles_to_try: List[str] = [role]
    if fallback:
        roles_to_try.extend(ROLE_FALLBACKS.get(role, []))

    for item in roles_to_try:
        qs = AIServiceConfig.objects.filter(role=item, is_active=True)
        if user is not None:
            own = qs.filter(created_by=user).first()
            if own:
                return own
        config = qs.order_by('-updated_at').first()
        if config:
            return config
    return None
