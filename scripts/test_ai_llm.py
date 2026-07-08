"""Quick check for browser_use_text model connectivity and quota."""
import asyncio
import os
import sys

import django

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from langchain_openai import ChatOpenAI

from apps.requirement_analysis.models import AIModelConfig
from apps.ui_automation.models import AIExecutionRecord


def main():
    cfg = AIModelConfig.objects.filter(role='browser_use_text', is_active=True).first()
    print('=== AI Model Config (browser_use_text) ===')
    if not cfg:
        print('NO ACTIVE CONFIG FOUND')
        return 1

    print(f'id={cfg.id} name={cfg.name} model_type={cfg.model_type}')
    print(f'model_name={cfg.model_name}')
    print(f'base_url={cfg.base_url}')
    if cfg.api_key and len(cfg.api_key) > 12:
        print(f'api_key_prefix={cfg.api_key[:12]}...')
    else:
        print(f'api_key={cfg.api_key}')
    print(f'temperature={cfg.temperature} is_active={cfg.is_active}')

    print('\n=== Latest 3 AI Execution Records ===')
    for record in AIExecutionRecord.objects.order_by('-start_time')[:3]:
        log_tail = (record.logs or '')[-400:]
        print(f'id={record.id} status={record.status} case={record.case_name!r} duration={record.duration}')
        print('  log_tail:', log_tail.replace('\n', ' | ')[:350])
        print()

    temp = cfg.temperature if cfg.temperature is not None else 0.0
    if 'kimi' in (cfg.model_name or '').lower():
        temp = 1.0

    llm = ChatOpenAI(
        model=cfg.model_name,
        api_key=cfg.api_key,
        base_url=cfg.base_url,
        temperature=temp,
    )

    async def test_llm():
        print('=== LLM Connectivity Test ===')
        try:
            response = await asyncio.wait_for(llm.ainvoke('Reply with OK only.'), timeout=45.0)
            content = response.content if hasattr(response, 'content') else str(response)
            print(f'SUCCESS: {content[:200]!r}')
            return 0
        except Exception as exc:
            print(f'FAILED: {type(exc).__name__}: {exc}')
            return 2

    return asyncio.run(test_llm())


if __name__ == '__main__':
    raise SystemExit(main())
