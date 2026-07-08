"""
国内网络经 OpenRouter 访问时的推荐模型默认值（已验证 DeepSeek 系列可用，Claude/GPT 常因地区 403）。

环境变量（可选覆盖）：
  OPENROUTER_API_KEY
  OPENROUTER_BASE_URL   默认 https://openrouter.ai/api/v1
  OPENROUTER_MODEL_BROWSER   默认 deepseek/deepseek-v3.2
  OPENROUTER_MODEL_WRITER    默认 deepseek/deepseek-v3.2
  OPENROUTER_MODEL_REVIEWER  默认 deepseek/deepseek-v3.2
  OPENROUTER_MODEL_API       默认 deepseek/deepseek-v3.2
"""
import os
from typing import Any, Dict, List

DEFAULT_OPENROUTER_BASE_URL = 'https://openrouter.ai/api/v1'

# 国内 OpenRouter 实测 deepseek/deepseek-chat-v3.1 可用；v3.2 能力更强，优先推荐
DEFAULT_MODEL = 'deepseek/deepseek-v3.2'

AIMODEL_ROLE_PRESETS: List[Dict[str, Any]] = [
    {
        'role': 'browser_use_text',
        'name': 'OpenRouter-DeepSeek-AI执行',
        'model_type': 'other',
        'model_env': 'OPENROUTER_MODEL_BROWSER',
        'max_tokens': 8192,
        'temperature': 0.0,
        'top_p': 0.9,
    },
    {
        'role': 'writer',
        'name': 'OpenRouter-DeepSeek-用例编写',
        'model_type': 'other',
        'model_env': 'OPENROUTER_MODEL_WRITER',
        'max_tokens': 8192,
        'temperature': 0.5,
        'top_p': 0.9,
    },
    {
        'role': 'reviewer',
        'name': 'OpenRouter-DeepSeek-用例评审',
        'model_type': 'other',
        'model_env': 'OPENROUTER_MODEL_REVIEWER',
        'max_tokens': 8192,
        'temperature': 0.3,
        'top_p': 0.9,
    },
]

API_TESTING_ROLE_PRESETS: List[Dict[str, Any]] = [
    {'role': 'doc_extractor', 'name': 'API文档提取', 'temperature': 0.3},
    {'role': 'naming', 'name': '参数命名规范化', 'temperature': 0.2},
    {'role': 'mock_data', 'name': '模拟数据生成', 'temperature': 0.6},
    {'role': 'description', 'name': '参数描述补全', 'temperature': 0.4},
]


def get_openrouter_api_key(explicit: str = '') -> str:
    return (explicit or os.environ.get('OPENROUTER_API_KEY') or '').strip()


def get_openrouter_base_url(explicit: str = '') -> str:
    url = (explicit or os.environ.get('OPENROUTER_BASE_URL') or DEFAULT_OPENROUTER_BASE_URL).strip()
    return url.rstrip('/')


def resolve_model_name(env_key: str, default: str = DEFAULT_MODEL) -> str:
    return (os.environ.get(env_key) or default).strip()


def get_api_testing_model_name() -> str:
    return (os.environ.get('OPENROUTER_MODEL_API') or DEFAULT_MODEL).strip()
