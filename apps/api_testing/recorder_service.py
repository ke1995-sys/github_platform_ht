"""
流量录制服务：HAR 解析、执行捕获、AI 依赖分析与场景落库
"""
import json
import logging
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from django.utils import timezone

from .ai_helpers import get_ai_config
from .models import AIGenerationRecord, ApiCollection, ApiRecordingSession, ApiRecordedEvent, ApiRequest, TestSuite
from .recording_analysis import (
    build_ai_enrichment_prompt,
    build_steps_from_events,
    build_rule_skeleton_summary,
    assess_recording_quality,
    finalize_analysis_result,
    merge_ai_result,
    analyze_with_rules,
    step_from_event,
    normalize_step,
)
from .event_summary import infer_event_summary_rule
from .scenario_generator import save_scenario_to_project
from .swagger_service import call_ai_chat

logger = logging.getLogger(__name__)

AI_FILTER_MAX_TOKENS = 1024
AI_FILTER_CANDIDATE_LIMIT = 50

CN_PATH_HINTS = {
    '登录': 'login',
    '认证': 'auth',
    '邮件': 'mail',
    '发邮件': 'mail',
    '发送': 'send',
    '搜索': 'search',
    '查询': 'search',
    '企业': 'enterprise',
    '租户': 'tenant',
    '保存': 'save',
    '创建': 'create',
}


class SaveNameConflictError(ValueError):
    def __init__(self, message: str, conflicts: List[dict]):
        super().__init__(message)
        self.conflicts = conflicts

STATIC_SUFFIXES = (
    '.js', '.css', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.woff', '.woff2', '.map'
)


def _append_log(record: Optional[AIGenerationRecord], message: str):
    if not record:
        return
    ts = timezone.now().strftime('%Y-%m-%d %H:%M:%S')
    record.logs = (record.logs or '') + f'[{ts}] {message}\n'
    record.save(update_fields=['logs', 'updated_at'])


def should_capture_url(url: str) -> bool:
    lower = (url or '').lower().strip()
    if not lower:
        return False
    if '{{' in lower or '${' in lower:
        return False
    if lower.startswith('/'):
        path = lower.split('?', 1)[0]
        return not any(path.endswith(suffix) for suffix in STATIC_SUFFIXES)
    if not lower.startswith('http'):
        return False
    path = lower.split('?', 1)[0]
    return not any(path.endswith(suffix) for suffix in STATIC_SUFFIXES)


def parse_har_content(content: str) -> List[dict]:
    data = json.loads(content)
    log = data.get('log') or data
    entries = log.get('entries') or []
    events = []
    for entry in entries:
        req = entry.get('request') or {}
        res = entry.get('response') or {}
        url = req.get('url', '')
        if not should_capture_url(url):
            continue
        headers = []
        for h in req.get('headers') or []:
            name = h.get('name', '')
            if name.lower() in ('content-length', 'host', 'connection'):
                continue
            headers.append({'key': name, 'value': h.get('value', ''), 'enabled': True})
        params = {}
        for q in req.get('queryString') or []:
            params[q.get('name', '')] = q.get('value', '')
        body_text = ''
        post = req.get('postData') or {}
        if post.get('text'):
            body_text = post.get('text')
        try:
            body_data = json.loads(body_text) if body_text else {}
            body = {'type': 'json', 'data': body_data}
        except json.JSONDecodeError:
            body = {'type': 'raw', 'data': body_text}

        events.append({
            'method': (req.get('method') or 'GET').upper(),
            'url': url,
            'headers': headers,
            'params': params,
            'body': body,
            'status_code': res.get('status'),
            'response_body': (res.get('content') or {}).get('text', '')[:8000],
            'duration_ms': int(entry.get('time') or 0),
        })
    return events


def deduplicate_events(events: List[dict]) -> List[dict]:
    seen = set()
    result = []
    for ev in events:
        key = (ev.get('method'), ev.get('url'), json.dumps(ev.get('body'), sort_keys=True, default=str)[:200])
        if key in seen:
            continue
        seen.add(key)
        result.append(ev)
    return result


def _default_step_name(method: str, url: str) -> str:
    path = urlparse(url).path.rstrip('/')
    segment = path.split('/')[-1] if path else 'root'
    return f'{method} {segment}'


def event_dict_to_step(ev: dict, base_url: str = '', name: str = '') -> dict:
    step = step_from_event(ev, base_url, name=name)
    clean = {k: v for k, v in step.items() if k != 'event_id'}
    return clean


def events_to_steps(events: List[dict], base_url: str = '') -> List[dict]:
    """规则：将录制事件转为测试步骤（保留录制 body/header）。"""
    return build_steps_from_events(events, base_url)


def _guess_base_url(url: str) -> str:
    parsed = urlparse(url)
    return f'{parsed.scheme}://{parsed.netloc}'


def build_recorded_event_fields(ev: dict) -> dict:
    """构建 ApiRecordedEvent 创建字段（含规则说明）。"""
    summary, summary_source = infer_event_summary_rule(
        ev.get('method', 'GET'),
        ev.get('url', ''),
        ev.get('body'),
        ev.get('params'),
    )
    return {
        'method': ev.get('method', 'GET'),
        'url': ev.get('url', ''),
        'headers': ev.get('headers') or [],
        'params': ev.get('params') or {},
        'body': ev.get('body') or {},
        'status_code': ev.get('status_code'),
        'response_body': (ev.get('response_body') or '')[:8000],
        'duration_ms': ev.get('duration_ms'),
        'summary': summary,
        'summary_source': summary_source,
    }


def load_session_events(session: ApiRecordingSession, event_ids: Optional[List[int]] = None) -> List[dict]:
    qs = session.events.order_by('order', 'id')
    if event_ids:
        qs = qs.filter(id__in=event_ids)
    return list(qs.values(
        'id', 'order', 'method', 'url', 'headers', 'params', 'body',
        'status_code', 'response_body', 'summary', 'summary_source',
    ))


def _compact_events_for_prompt(events: List[dict], limit: int = 120) -> List[dict]:
    """优先保留 POST 及路径多样的请求，避免只取列表前 N 条漏掉关键写操作。"""

    def compact_one(ev: dict) -> dict:
        url = ev.get('url') or ''
        return {
            'id': ev.get('id'),
            'order': ev.get('order'),
            'method': ev.get('method'),
            'url': url[:240],
            'path': urlparse(url).path[:120],
            'status': ev.get('status_code'),
        }

    priority = []
    regular = []
    seen_ids = set()
    for ev in events:
        item = compact_one(ev)
        ev_id = ev.get('id')
        if ev_id in seen_ids:
            continue
        seen_ids.add(ev_id)
        if (ev.get('method') or '').upper() == 'POST':
            priority.append(item)
        else:
            regular.append(item)

    return (priority + regular)[:limit]


def _expand_intent_for_match(intent: str) -> str:
    text = (intent or '').strip()
    for cn, en in CN_PATH_HINTS.items():
        if cn in text:
            text += f' {en}'
    return text


def _count_intent_segments(intent: str) -> int:
    segments = re.split(
        r'(?:到|->|→|以及|然后|之后|并且|和|、|，|,|\s+then\s+|\s+and\s+)',
        (intent or '').strip(),
        flags=re.IGNORECASE,
    )
    return len([s for s in segments if len((s or '').strip()) >= 2]) or 1


def _keyword_match_confident(intent: str, keyword_ids: List[int]) -> bool:
    if not keyword_ids:
        return False
    seg_count = _count_intent_segments(intent)
    if seg_count <= 1:
        return len(keyword_ids) >= 1
    return len(keyword_ids) >= seg_count or len(keyword_ids) >= max(2, int(seg_count * 0.7))


def _events_by_ids_ordered(events: List[dict], ids: List[int]) -> List[dict]:
    order_map = {e['id']: e for e in events if e.get('id') is not None}
    return [order_map[i] for i in ids if i in order_map]


def _narrow_events_for_ai(events: List[dict], keyword_ids: List[int], limit: int = AI_FILTER_CANDIDATE_LIMIT) -> List[dict]:
    """缩小 AI 精筛候选集。"""
    if keyword_ids:
        ordered = _events_by_ids_ordered(events, keyword_ids)
        used = {e.get('id') for e in ordered}
        extras: List[dict] = []
        for ev in events:
            if len(ordered) + len(extras) >= limit:
                break
            if ev.get('id') in used:
                continue
            if (ev.get('method') or '').upper() == 'POST':
                extras.append(ev)
        return (ordered + extras)[:limit]

    priority: List[dict] = []
    regular: List[dict] = []
    seen: set = set()
    for ev in events:
        ev_id = ev.get('id')
        if ev_id in seen:
            continue
        seen.add(ev_id)
        if (ev.get('method') or '').upper() == 'POST':
            priority.append(ev)
        else:
            regular.append(ev)
    return (priority + regular)[:limit]


def _compact_events_for_ai(events: List[dict]) -> List[dict]:
    compact = []
    for ev in events:
        url = ev.get('url') or ''
        compact.append({
            'id': ev.get('id'),
            'order': ev.get('order'),
            'method': ev.get('method'),
            'url': url[:200],
            'path': urlparse(url).path[:100],
            'status': ev.get('status_code'),
        })
    return compact


def check_save_name_conflicts(
    *,
    project,
    collection_id: int,
    step_names: List[str],
    suite_name: str = '',
) -> List[dict]:
    conflicts: List[dict] = []
    names = [n.strip() for n in step_names if (n or '').strip()]
    if not names:
        return conflicts

    collection = ApiCollection.objects.filter(id=collection_id, project=project).first()
    if not collection:
        return conflicts

    for req in ApiRequest.objects.filter(collection=collection, name__in=names).values('id', 'name'):
        conflicts.append({
            'type': 'request',
            'name': req['name'],
            'id': req['id'],
        })

    suite_name = (suite_name or '').strip()
    if suite_name:
        existing_suite = TestSuite.objects.filter(project=project, name=suite_name).first()
        if existing_suite:
            conflicts.append({
                'type': 'suite',
                'name': suite_name,
                'id': existing_suite.id,
            })
    return conflicts


def _generic_keyword_match(events: List[dict], intent: str) -> List[int]:
    """无 AI 时的通用回退：用描述中的英文/路径片段匹配 URL，不含业务硬编码。"""
    text = _expand_intent_for_match(intent)
    if not text:
        return []

    segments = re.split(
        r'(?:到|->|→|以及|然后|之后|并且|和|、|，|,|\s+then\s+|\s+and\s+)',
        text,
        flags=re.IGNORECASE,
    )
    matched_ids: List[int] = []
    used = set()
    cursor = 0
    for seg in segments:
        seg = (seg or '').strip()
        if len(seg) < 2:
            continue
        tokens = [t.lower() for t in re.findall(r'[a-zA-Z][\w-]*', seg) if len(t) >= 3]
        if not tokens:
            continue
        best = None
        best_score = 0.0
        for ev in events[cursor:]:
            ev_id = ev.get('id')
            if ev_id in used:
                continue
            haystack = (ev.get('url') or '').lower()
            score = sum(2.0 for token in tokens if token in haystack)
            if (ev.get('method') or '').upper() == 'POST':
                score += 0.5
            if score > best_score:
                best_score = score
                best = ev
        if best and best_score > 0:
            matched_ids.append(best['id'])
            used.add(best['id'])
            cursor = next((i for i, e in enumerate(events) if e.get('id') == best['id']), cursor) + 1
    return matched_ids


def _normalize_matched_ids(raw_ids: List[Any], events: List[dict]) -> List[int]:
    id_set = {e['id'] for e in events if e.get('id') is not None}
    order_map = {e.get('order'): e['id'] for e in events if e.get('id') is not None}
    matched: List[int] = []
    seen = set()
    for raw in raw_ids or []:
        candidate = None
        try:
            num = int(raw)
        except (TypeError, ValueError):
            continue
        if num in id_set:
            candidate = num
        elif num in order_map:
            candidate = order_map[num]
        if candidate and candidate not in seen:
            matched.append(candidate)
            seen.add(candidate)
    return matched


def _describe_matched_events(matched_ids: List[int], events: List[dict]) -> str:
    if not matched_ids:
        return ''
    return f'已匹配 {len(matched_ids)} 条相关接口'


def filter_events_by_intent(events: List[dict], intent: str, user) -> dict:
    """根据自然语言描述，从候选事件中筛选匹配项（本地快筛 + AI 精筛）。"""
    intent = (intent or '').strip()
    if not intent:
        return {
            'matched_event_ids': [e['id'] for e in events if e.get('id')],
            'summary': '未输入描述，返回当前筛选列表',
            'method': 'all',
        }

    config = get_ai_config('scenario', user=user) or get_ai_config('description', user=user)
    method = 'keyword'
    summary = ''
    matched_ids: List[int] = []
    complete = True
    missing_steps: List[str] = []
    hints: List[str] = []
    suggested_query = ''

    keyword_ids = _generic_keyword_match(events, intent)

    # 仅在没有 AI 配置时，本地快筛足够才跳过云端
    if not config and _keyword_match_confident(intent, keyword_ids):
        matched_ids = keyword_ids
        summary = _describe_matched_events(matched_ids, events)
        hints.append('未配置 AI，已使用本地快筛匹配')
        return {
            'matched_event_ids': matched_ids,
            'summary': summary,
            'complete': True,
            'missing_steps': [],
            'suggested_query': '',
            'hints': hints,
            'method': 'keyword_fast',
        }

    if config:
        ai_candidates = _narrow_events_for_ai(events, keyword_ids)
        compact = _compact_events_for_ai(ai_candidates)
        scope_note = ''
        if keyword_ids:
            scope_note = (
                f'本地快筛预选 id {keyword_ids} 供参考；'
                f'请结合用户描述从以下 {len(compact)} 条候选中精筛并排序。'
            )
        prompt = f"""你是 API 测试专家。用户录制了 HTTP 请求，并用自然语言描述了关心的业务流程。

用户描述：{intent}
{scope_note}

候选请求（按时间顺序，id 为数据库主键）：
{json.dumps(compact, ensure_ascii=False)}

请从候选中选出与用户描述直接相关的请求，按业务流程顺序排列。忽略静态资源、心跳、验证码等无关请求。
只返回 JSON：
{{
  "matched_event_ids": [123, 456],
  "summary": "一句话说明已匹配到什么",
  "complete": true,
  "missing_steps": [],
  "suggested_query": "",
  "hints": []
}}

规则：
1. matched_event_ids 必须是候选列表中出现过的 id（整数），不要用 order 序号
2. 只返回用户描述中提到的步骤，不要擅自补充用户未描述的接口
3. 写操作优先于配置类 GET（如发邮件应对应 POST 而非仅列表接口）
4. 若用户描述的某步骤在候选列表中找不到，设置 complete=false，在 missing_steps 列出缺失步骤
5. suggested_query 给出一条更完整、可直接复制再搜的描述（用「→」连接各步骤）
6. hints 给出 1~3 条操作建议（如确认是否已录制、描述可更具体等）
7. 若完全无法匹配，matched_event_ids 可为空，但必须给出 suggested_query 和 hints"""
        try:
            content = call_ai_chat(
                config, prompt, timeout=45, max_tokens=AI_FILTER_MAX_TOKENS,
            )
            match = re.search(r'\{.*\}', content, re.DOTALL)
            if match:
                parsed = json.loads(match.group())
                raw_ids = parsed.get('matched_event_ids') or parsed.get('matched_ids') or []
                ai_ids = _normalize_matched_ids(raw_ids, events)
                matched_ids = ai_ids
                method = 'ai_refine' if keyword_ids else 'ai'
                complete = bool(parsed.get('complete', True))
                missing_steps = parsed.get('missing_steps') or []
                hints = parsed.get('hints') or []
                suggested_query = (parsed.get('suggested_query') or '').strip()
                summary = (parsed.get('summary') or '').strip() or _describe_matched_events(matched_ids, events)
                if keyword_ids:
                    hints.append(f'本地预选 {len(keyword_ids)} 条，AI 精筛后保留 {len(matched_ids)} 条')
                if keyword_ids and not matched_ids:
                    matched_ids = keyword_ids
                    method = 'keyword_fallback'
                    summary = _describe_matched_events(matched_ids, events)
                    hints.insert(0, 'AI 未命中，已回退本地快筛结果')
        except Exception as exc:
            logger.warning('AI 意图筛选失败，回退通用匹配: %s', exc)
            hints = [f'AI 调用失败({exc})，已回退本地快筛']
            if keyword_ids:
                matched_ids = keyword_ids
                method = 'keyword_fallback'
                summary = _describe_matched_events(matched_ids, events)
            else:
                summary = hints[0]
    else:
        hints = ['未配置 AI 服务：请在「API 测试 → AI 服务配置」中启用，或描述中包含 URL 里的英文路径词']

    if not matched_ids and keyword_ids:
        matched_ids = keyword_ids
        method = 'keyword'
        summary = _describe_matched_events(matched_ids, events)
        if '本地' not in ''.join(hints):
            hints.append('已使用本地快筛结果')

    if not matched_ids and not config:
        matched_ids = _generic_keyword_match(events, intent)
        if matched_ids:
            method = 'keyword'
            summary = _describe_matched_events(matched_ids, events)
            hints.append('当前为通用英文路径匹配，中文描述建议配置 AI 后重试')
        elif not hints:
            suggested_query = '从步骤A → 步骤B → 步骤C（用箭头列出完整操作流程）'
            hints = [
                '请用「→」或「到」连接各业务步骤，描述尽量具体',
                '示例：从登录 → 选择企业 → 发送邮件 → 按主题搜索已发送邮件',
                '若仍无结果，请确认对应操作已在录制列表中出现',
            ]

    if not matched_ids and config:
        if not suggested_query:
            suggested_query = '从登录 → 选择企业 → 发送邮件 → 按主题搜索已发送邮件'
        if not hints:
            hints = ['请按建议描述重新搜索，或确认录制列表中包含对应操作']

    if matched_ids and not summary:
        summary = _describe_matched_events(matched_ids, events)

    if not complete and missing_steps:
        hint_text = '；'.join(missing_steps[:3])
        if hint_text not in hints:
            hints.insert(0, f'可能缺少：{hint_text}')

    if not matched_ids:
        return {
            'matched_event_ids': [],
            'summary': summary or '未找到匹配接口',
            'complete': False,
            'missing_steps': missing_steps,
            'suggested_query': suggested_query,
            'hints': hints,
            'method': method,
        }

    return {
        'matched_event_ids': matched_ids,
        'summary': summary,
        'complete': complete,
        'missing_steps': missing_steps,
        'suggested_query': suggested_query,
        'hints': hints,
        'method': method,
    }


def analyze_recording_with_ai(
    session: ApiRecordingSession,
    user,
    record: Optional[AIGenerationRecord] = None,
    event_ids: Optional[List[int]] = None,
    intent_description: str = '',
) -> dict:
    config = get_ai_config('scenario', user=user) or get_ai_config('description', user=user)
    events = load_session_events(session, event_ids)
    if not events:
        raise ValueError('没有可分析的事件，请先筛选或勾选接口')

    base_url = session.base_url or ''

    if not config:
        result = analyze_with_rules(events, base_url)
        result = finalize_analysis_result(result)
        session.analysis_result = result
        session.status = 'analyzed'
        session.save(update_fields=['analysis_result', 'status', 'updated_at'])
        if record:
            _append_log(record, '使用规则引擎完成录制分析')
        return result

    scope_note = ''
    if intent_description:
        scope_note = f'用户关注的业务流程：{intent_description}'
    if event_ids:
        scope_note += f'\n本次仅分析筛选后的 {len(events)} 条请求。'

    base_steps = build_steps_from_events(events, base_url)
    quality_issues = assess_recording_quality(events)
    rule_skeleton = build_rule_skeleton_summary(base_steps)
    prompt = build_ai_enrichment_prompt(
        events, intent_description, scope_note, rule_skeleton, quality_issues,
    )

    try:
        content = call_ai_chat(config, prompt, timeout=90, max_tokens=2048)
        match = re.search(r'\{.*\}', content, re.DOTALL)
        if not match:
            raise ValueError('AI 返回格式无效')
        ai_payload = json.loads(match.group())
        result = merge_ai_result(events, base_url, ai_payload)
        result = finalize_analysis_result(result)
        session.analysis_result = result
        session.status = 'analyzed'
        session.save(update_fields=['analysis_result', 'status', 'updated_at'])
        if record:
            _append_log(record, 'AI 增强分析完成（录制骨架+校验）')
        return result
    except Exception as exc:
        logger.warning('AI 录制分析失败，回退规则: %s', exc)
        result = analyze_with_rules(events, base_url)
        result['warnings'] = [f'AI 分析失败({exc})，已回退规则引擎'] + list(result.get('warnings') or [])
        result = finalize_analysis_result(result)
        session.analysis_result = result
        session.status = 'analyzed'
        session.save(update_fields=['analysis_result', 'status', 'updated_at'])
        if record:
            _append_log(record, f'AI 失败，规则回退: {exc}')
        return result


def save_recording_scenario(
    session: ApiRecordingSession,
    user,
    scenario_name: str = '',
    collection_id: Optional[int] = None,
    items: Optional[List[dict]] = None,
    analysis_steps: Optional[List[dict]] = None,
) -> dict:
    steps: List[dict] = []
    if analysis_steps is not None:
        event_list = list(session.events.order_by('order', 'id').values(
            'id', 'order', 'method', 'url', 'headers', 'params', 'body', 'status_code', 'response_body'
        ))
        event_map = {e['id']: e for e in event_list}
        for step in analysis_steps:
            if not step or step.get('enabled') is False:
                continue
            clean = {k: v for k, v in step.items() if k != 'enabled'}
            eid = clean.pop('event_id', None)
            ev = event_map.get(eid) if eid else None
            if ev:
                normalized, _ = normalize_step(clean, ev)
                out = {k: v for k, v in normalized.items() if k not in ('event_id', 'ai_insight')}
                steps.append(out)
            elif clean:
                clean.pop('ai_insight', None)
                steps.append(clean)
    elif items:
        event_map = {
            ev.id: ev for ev in session.events.order_by('order', 'id')
        }
        for item in items:
            if not item.get('enabled', True):
                continue
            ev = event_map.get(item.get('event_id'))
            if not ev:
                continue
            steps.append(event_dict_to_step({
                'method': ev.method,
                'url': ev.url,
                'headers': ev.headers,
                'params': ev.params,
                'body': ev.body,
                'status_code': ev.status_code,
                'response_body': ev.response_body,
                'order': ev.order,
            }, session.base_url, name=(item.get('name') or '').strip()))
    elif session.analysis_result:
        steps = (session.analysis_result or {}).get('steps') or []
    if not steps:
        steps = events_to_steps(
            list(session.events.order_by('order', 'id').values()),
            session.base_url,
        )
    if not steps:
        raise ValueError('没有可保存的步骤')

    scenario_name = (scenario_name or '').strip()
    # 已选目标集合且未填套件名：仅写入集合，不创建测试套件
    create_suite = bool(scenario_name) or not collection_id
    resolved_suite_name = scenario_name or f'{session.name}-录制场景'

    if not collection_id:
        collection_name = (session.name or '').strip()
        if not collection_name:
            collection_name = resolved_suite_name.replace('-场景', '').replace('-录制场景', '').strip() or '录制'
        collection, _ = ApiCollection.objects.get_or_create(
            project=session.project,
            name=collection_name,
            parent=None,
            defaults={'description': '流量录制自动生成', 'order': 0},
        )
        collection_id = collection.id

    step_names = [(s.get('name') or '').strip() or f'步骤{i + 1}' for i, s in enumerate(steps)]
    conflicts = check_save_name_conflicts(
        project=session.project,
        collection_id=collection_id,
        step_names=step_names,
        suite_name=resolved_suite_name if create_suite else '',
    )
    if conflicts:
        names = '、'.join(c['name'] for c in conflicts[:8])
        raise SaveNameConflictError(
            f'目标集合或项目中已存在同名用例：{names}，请修改名称或删除已有用例后重试',
            conflicts,
        )

    suite, request_ids = save_scenario_to_project(
        project=session.project,
        user=user,
        scenario_name=resolved_suite_name if create_suite else '',
        steps=steps,
        tag='录制生成',
        environment=None,
        collection_id=collection_id,
    )
    session.status = 'saved'
    session.saved_suite_id = suite.id if suite else None
    session.saved_request_ids = request_ids
    session.save(update_fields=['status', 'saved_suite_id', 'saved_request_ids', 'updated_at'])
    return {
        'suite_id': suite.id if suite else None,
        'request_ids': request_ids,
        'step_count': len(steps),
        'collection_id': collection_id,
        'collection_only': not create_suite,
    }


def import_events_to_session(session: ApiRecordingSession, events: List[dict], replace: bool = False):
    if replace:
        session.events.all().delete()
    start = session.events.count()
    for index, ev in enumerate(events):
        fields = build_recorded_event_fields(ev)
        ApiRecordedEvent.objects.create(
            session=session,
            order=start + index + 1,
            **fields,
        )
    session.event_count = session.events.count()
    session.save(update_fields=['event_count', 'updated_at'])
