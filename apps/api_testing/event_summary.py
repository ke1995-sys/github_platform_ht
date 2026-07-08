"""录制事件中文说明：规则推断 + AI 批量生成。"""
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from .ai_helpers import get_ai_config
from .swagger_service import call_ai_chat

logger = logging.getLogger(__name__)

AI_SUMMARY_MAX_TOKENS = 2048
AI_SUMMARY_BATCH_SIZE = 35

INIT_PATH_KEYWORDS = (
    'menu', 'dict', 'config', 'heartbeat', 'ping', 'unread', 'notice',
    'banner', 'permission', 'metadata', 'bootstrap', 'init', 'setting',
)
NOISE_PATH_KEYWORDS = ('imgverificationcode', 'captcha', 'favicon', 'analytics', 'track')


def _body_text(body: Any) -> str:
    if not body:
        return ''
    if isinstance(body, dict):
        if body.get('type') == 'json':
            return json.dumps(body.get('data') or {}, ensure_ascii=False)
        if body.get('type') == 'raw':
            return str(body.get('data') or '')
        return json.dumps(body, ensure_ascii=False)
    return str(body)


def infer_event_summary_rule(
    method: str,
    url: str,
    body: Any = None,
    params: Any = None,
) -> Tuple[str, str]:
    """根据 method/url/body 生成规则说明，返回 (summary, source=rule)。"""
    method_upper = (method or 'GET').upper()
    url_lower = (url or '').lower()
    path = urlparse(url or '').path.lower()
    haystack = ' '.join([
        path,
        url_lower,
        _body_text(body).lower(),
        json.dumps(params or {}, ensure_ascii=False).lower(),
    ])

    if any(k in url_lower for k in NOISE_PATH_KEYWORDS):
        return '验证码/静态资源（可忽略）', 'rule'

    if any(k in path for k in INIT_PATH_KEYWORDS):
        return '页面初始化/配置加载（进页自动调用）', 'rule'

    if method_upper == 'DELETE' or re.search(r'/(delete|remove|del)(/|$)', path):
        return '删除数据', 'rule'

    if method_upper in ('POST', 'PUT', 'PATCH'):
        if any(k in path for k in ('login', 'auth', 'signin', 'token', 'oauth')):
            return '登录/认证', 'rule'
        if any(k in path for k in ('search', 'query', 'list', 'page')) and 'save' not in path:
            return '查询/搜索（写方法）', 'rule'
        if any(k in haystack for k in ('subject', 'sendmail', 'mailto', '收件', '发件')):
            return '发送/保存邮件', 'rule'
        if any(k in path for k in ('send', 'mail', 'email', 'smtp')):
            return '发送/保存邮件', 'rule'
        if any(k in path for k in ('save', 'create', 'add', 'insert', 'submit', 'store')):
            return '新增/保存数据', 'rule'
        if any(k in path for k in ('update', 'edit', 'modify', 'patch')):
            return '更新数据', 'rule'
        return '提交数据（写操作）', 'rule'

    if method_upper == 'GET':
        if any(k in path for k in ('login', 'auth', 'signin', 'token')):
            return '登录/认证相关', 'rule'
        if any(k in path for k in ('search', 'query', 'find', 'list', 'page')):
            return '查询/搜索列表', 'rule'
        if any(k in path for k in ('detail', 'info', 'view', 'get')):
            return '查询详情', 'rule'
        if any(k in path for k in ('download', 'export')):
            return '下载/导出', 'rule'
        return '查询数据', 'rule'

    return 'HTTP 请求', 'rule'


def apply_rule_summaries_to_events(events_qs, *, overwrite_ai: bool = False) -> int:
    """为 queryset 批量写入规则说明。默认不覆盖 AI 生成的说明。"""
    updated = 0
    for event in events_qs.iterator():
        if event.summary_source == 'ai' and not overwrite_ai:
            continue
        summary, source = infer_event_summary_rule(
            event.method,
            event.url,
            event.body,
            event.params,
        )
        if event.summary != summary or event.summary_source != source:
            event.summary = summary
            event.summary_source = source
            event.save(update_fields=['summary', 'summary_source'])
            updated += 1
    return updated


def _compact_event_for_ai_summary(event) -> dict:
    body_preview = _body_text(getattr(event, 'body', None))[:300]
    return {
        'id': event.id,
        'method': event.method,
        'path': urlparse(event.url or '').path[:120],
        'url': (event.url or '')[:200],
        'body_preview': body_preview,
        'status': getattr(event, 'status_code', None),
    }


def batch_generate_event_summaries_ai(events: List, user) -> Dict[int, str]:
    """AI 批量生成接口说明，返回 {event_id: summary}。"""
    config = get_ai_config('description', user=user) or get_ai_config('scenario', user=user)
    if not config:
        raise ValueError('未配置 AI 服务，请在「API 测试 → AI 服务配置」中启用')

    results: Dict[int, str] = {}
    for start in range(0, len(events), AI_SUMMARY_BATCH_SIZE):
        chunk = events[start:start + AI_SUMMARY_BATCH_SIZE]
        compact = [_compact_event_for_ai_summary(ev) for ev in chunk]
        prompt = f"""你是 API 测试专家。用户录制了 HTTP 流量，需要为每条接口写一句简短中文说明，便于区分「用户操作接口」和「进页自动调用」。

要求：
1. 每条 summary 15~40 字，说明业务含义（如「发送邮件」「按主题搜索邮件」「加载左侧菜单」）
2. 进页初始化、字典、菜单、心跳等标注为「页面初始化：xxx」
3. 只根据给定 method/path/body 推断，不要编造未出现的业务
4. id 必须与输入一致

只返回 JSON：
{{"summaries": [{{"id": 123, "summary": "发送邮件并保存"}}]}}

录制接口：
{json.dumps(compact, ensure_ascii=False)}"""
        content = call_ai_chat(config, prompt, timeout=60, max_tokens=AI_SUMMARY_MAX_TOKENS)
        match = re.search(r'\{.*\}', content, re.DOTALL)
        if not match:
            continue
        try:
            parsed = json.loads(match.group())
        except json.JSONDecodeError:
            logger.warning('AI summary JSON parse failed')
            continue
        id_set = {ev.id for ev in chunk}
        for item in parsed.get('summaries') or []:
            try:
                event_id = int(item.get('id'))
            except (TypeError, ValueError):
                continue
            if event_id not in id_set:
                continue
            summary = (item.get('summary') or '').strip()
            if summary:
                results[event_id] = summary[:200]
    return results


def annotate_session_events(session, user, *, mode: str = 'rule', event_ids: Optional[List[int]] = None) -> dict:
    """为会话内事件生成/刷新说明。"""
    qs = session.events.all().order_by('order', 'id')
    if event_ids:
        qs = qs.filter(id__in=event_ids)

    if mode == 'rule':
        count = apply_rule_summaries_to_events(qs)
        return {'mode': 'rule', 'updated_count': count}

    if mode == 'ai':
        events = list(qs)
        if not events:
            return {'mode': 'ai', 'updated_count': 0}
        mapping = batch_generate_event_summaries_ai(events, user)
        updated = 0
        for event in events:
            summary = mapping.get(event.id)
            if not summary:
                continue
            event.summary = summary
            event.summary_source = 'ai'
            event.save(update_fields=['summary', 'summary_source'])
            updated += 1
        return {
            'mode': 'ai',
            'updated_count': updated,
            'missing_count': max(0, len(events) - updated),
        }

    raise ValueError(f'Unsupported annotate mode: {mode}')
