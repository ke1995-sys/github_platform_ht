"""按千问用例评审配置，统一全平台 AI 模型（OpenRouter 通义千问）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')

import django

django.setup()

from django.contrib.auth import get_user_model
from django.db import transaction

from apps.api_testing.models import AIServiceConfig
from apps.requirement_analysis.models import AIModelConfig

# 与「千问用例评审」一致：OpenRouter + 通义千问（DashScope 欠费时仍可用）
OPENROUTER_BASE = 'https://openrouter.ai/api/v1'
MODEL_QWEN = 'qwen/qwen3.7-plus'  # 实测可用，覆盖编写/评审/UI/API 场景

AIMODEL_PRESETS = [
    {
        'role': 'writer',
        'name': '千问-用例编写',
        'model_type': 'other',
        'model_name': MODEL_QWEN,
        'max_tokens': 8192,
        'temperature': 0.5,
        'top_p': 0.9,
    },
    {
        'role': 'reviewer',
        'name': '千问-用例评审',
        'model_type': 'other',
        'model_name': MODEL_QWEN,
        'max_tokens': 8192,
        'temperature': 0.3,
        'top_p': 0.9,
    },
    {
        'role': 'browser_use_text',
        'name': '千问-UI智能模式',
        'model_type': 'other',
        'model_name': MODEL_QWEN,
        'max_tokens': 4096,
        'temperature': 0.1,
        'top_p': 0.9,
    },
]

API_PRESETS = [
    {
        'role': 'doc_extractor',
        'name': '千问-API文档提取',
        'model_name': MODEL_QWEN,
        'max_tokens': 8192,
        'temperature': 0.3,
    },
    {
        'role': 'naming',
        'name': '千问-参数命名规范化',
        'model_name': MODEL_QWEN,
        'max_tokens': 2048,
        'temperature': 0.2,
    },
    {
        'role': 'mock_data',
        'name': '千问-模拟数据生成',
        'model_name': MODEL_QWEN,
        'max_tokens': 4096,
        'temperature': 0.7,
    },
    {
        'role': 'description',
        'name': '千问-参数描述补全',
        'model_name': MODEL_QWEN,
        'max_tokens': 4096,
        'temperature': 0.4,
    },
]

def resolve_openrouter_key(user):
    env_key = os.environ.get('OPENROUTER_API_KEY', '').strip()
    if env_key:
        return env_key
    for cfg in AIModelConfig.objects.filter(created_by=user).order_by('-updated_at'):
        if cfg.api_key and cfg.api_key.startswith('sk-or-'):
            return cfg.api_key
    raise SystemExit(
        '未找到 OpenRouter API Key。请设置环境变量 OPENROUTER_API_KEY，'
        '或在「用例评审」配置中填写千问 OpenRouter 密钥后重试。'
    )


def main(username='admin'):
    user = get_user_model().objects.filter(username=username).first()
    if not user:
        raise SystemExit(f'用户不存在: {username}')

    api_key = resolve_openrouter_key(user)

    with transaction.atomic():
        for preset in AIMODEL_PRESETS:
            AIModelConfig.objects.filter(role=preset['role'], is_active=True).exclude(
                created_by=user
            ).update(is_active=False)

            config, _ = AIModelConfig.objects.update_or_create(
                created_by=user,
                role=preset['role'],
                defaults={
                    'name': preset['name'],
                    'model_type': preset['model_type'],
                    'api_key': api_key,
                    'base_url': OPENROUTER_BASE,
                    'model_name': preset['model_name'],
                    'max_tokens': preset['max_tokens'],
                    'temperature': preset['temperature'],
                    'top_p': preset['top_p'],
                    'is_active': True,
                },
            )
            print(
                f'[AIModel] {preset["role"]}: {preset["model_name"]} '
                f'temp={preset["temperature"]} max_tokens={preset["max_tokens"]} id={config.id}'
            )

        for preset in API_PRESETS:
            config, _ = AIServiceConfig.objects.update_or_create(
                created_by=user,
                role=preset['role'],
                defaults={
                    'name': preset['name'],
                    'service_type': 'qwen',
                    'api_key': api_key,
                    'base_url': OPENROUTER_BASE,
                    'model_name': preset['model_name'],
                    'max_tokens': preset['max_tokens'],
                    'temperature': preset['temperature'],
                    'is_active': True,
                },
            )
            AIServiceConfig.objects.filter(
                created_by=user, role=preset['role']
            ).exclude(id=config.id).update(is_active=False)
            print(
                f'[API AI] {preset["role"]}: {preset["model_name"]} '
                f'temp={preset["temperature"]} max_tokens={preset["max_tokens"]} id={config.id}'
            )

    print('完成：已统一配置 3 个需求分析/UI 角色 + 4 个接口测试 AI 角色')


if __name__ == '__main__':
    main()
