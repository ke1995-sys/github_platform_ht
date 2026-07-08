"""
UI 自动化页面录制服务
通过 Playwright 打开真实浏览器，注入录制脚本，采集操作并生成可编辑的元素/步骤预览。
"""
import json
import logging
import re
import threading
import time
from functools import partial
from typing import Dict, List, Optional, Tuple

from django.db import close_old_connections
from django.utils import timezone

from .models import Element, LocatorStrategy, RecordingSession, TestCase, TestCaseStep, UiProject
from .navigation_utils import navigate_page_sync

logger = logging.getLogger(__name__)

DEFAULT_BROWSER_OPTIONS = {
    'page_zoom': 85,
    'viewport_width': 1280,
    'viewport_height': 720,
}


def get_browser_options(session: RecordingSession) -> dict:
    opts = (session.result_summary or {}).get('browser_options') or {}
    return {
        'page_zoom': int(opts.get('page_zoom', DEFAULT_BROWSER_OPTIONS['page_zoom'])),
        'viewport_width': int(opts.get('viewport_width', DEFAULT_BROWSER_OPTIONS['viewport_width'])),
        'viewport_height': int(opts.get('viewport_height', DEFAULT_BROWSER_OPTIONS['viewport_height'])),
    }


def _apply_page_zoom(page, zoom_percent: int) -> None:
    zoom_percent = max(50, min(100, int(zoom_percent)))
    zoom = zoom_percent / 100.0
    try:
        page.evaluate(
            """(zoom) => {
                const root = document.documentElement;
                if (root) root.style.zoom = String(zoom);
                if (document.body) document.body.style.overflow = 'auto';
            }""",
            zoom,
        )
    except Exception as err:
        logger.warning('页面缩放失败: %s', err)

STRATEGY_NAME_MAP = {
    'id': 'ID',
    'css': 'CSS',
    'xpath': 'XPath',
    'name': 'name',
    'placeholder': 'placeholder',
    'text': 'text',
}

RECORDER_INIT_SCRIPT = """
() => {
  if (window.__testhubRecorderInstalled) return;
  window.__testhubRecorderInstalled = true;

  const guessType = (el) => {
    const tag = (el.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea') return 'INPUT';
    if (tag === 'button') return 'BUTTON';
    if (tag === 'a') return 'LINK';
    if (tag === 'select') return 'DROPDOWN';
    return 'CONTAINER';
  };

  const escapeXPathLiteral = (value) => {
    if (value.indexOf('"') === -1) {
      return '"' + value + '"';
    }
    if (value.indexOf("'") === -1) {
      return "'" + value + "'";
    }
    return "concat('" + value.split("'").join("', \\\"'\\\", '") + "')";
  };

  const buildCssPath = (el) => {
    if (!el || el.nodeType !== 1) return '';
    const parts = [];
    let current = el;
    while (current && current.nodeType === 1 && current.tagName.toLowerCase() !== 'html') {
      let part = current.tagName.toLowerCase();
      if (current.id && !/\\d{5,}/.test(current.id)) {
        parts.unshift('#' + current.id);
        break;
      }
      const parent = current.parentElement;
      if (parent) {
        const siblings = Array.from(parent.children).filter((c) => c.tagName === current.tagName);
        if (siblings.length > 1) {
          const index = siblings.indexOf(current) + 1;
          part += ':nth-of-type(' + index + ')';
        }
      }
      parts.unshift(part);
      current = parent;
    }
    return parts.join(' > ');
  };

  const buildSelector = (el) => {
    if (!el || el.nodeType !== 1) return null;
    const tag = el.tagName.toLowerCase();
    const element_type = guessType(el);

    const placeholder = el.getAttribute('placeholder');
    if (placeholder && (tag === 'input' || tag === 'textarea')) {
      return { strategy: 'placeholder', value: placeholder, element_type: 'INPUT' };
    }

    const elId = el.id || '';
    const isUnstableId = /^el-id-/i.test(elId) || /\\d{5,}/.test(elId);
    if (elId && !isUnstableId) {
      return { strategy: 'id', value: elId, element_type: element_type };
    }

    const name = el.getAttribute('name');
    if (name) {
      return { strategy: 'name', value: name, element_type: element_type };
    }

    if (tag === 'input' || tag === 'textarea') {
      const formItem = el.closest('.el-form-item, .ant-form-item, [class*="form-item"]');
      if (formItem) {
        const labelEl = formItem.querySelector('label');
        const labelText = labelEl ? (labelEl.innerText || labelEl.textContent || '').trim() : '';
        if (labelText && labelText.length <= 30) {
          const lit = escapeXPathLiteral(labelText);
          return {
            strategy: 'xpath',
            value: '//*[self::label or self::span][normalize-space()=' + lit + ']/following::input[1] | //*[self::label or self::span][normalize-space()=' + lit + ']/ancestor::*[contains(@class,"form-item")][1]//input[1]',
            element_type: 'INPUT'
          };
        }
      }
    }

    const testId = el.getAttribute('data-testid');
    if (testId) {
      return { strategy: 'css', value: '[data-testid="' + testId + '"]', element_type: element_type };
    }

    const aria = el.getAttribute('aria-label');
    if (aria) {
      return { strategy: 'css', value: '[aria-label="' + aria + '"]', element_type: element_type };
    }

    const text = (el.innerText || el.textContent || '').trim();
    if (tag === 'img') {
      const alt = (el.getAttribute('alt') || '').trim();
      if (alt && alt.length <= 50) {
        return { strategy: 'css', value: 'img[alt="' + alt.replace(/"/g, '\\"') + '"]', element_type: 'IMAGE' };
      }
      const src = el.getAttribute('src') || '';
      if (src) {
        const fileName = src.split('/').pop().split('?')[0];
        if (fileName && fileName.length <= 80) {
          return { strategy: 'css', value: 'img[src*="' + fileName.replace(/"/g, '\\"') + '"]', element_type: 'IMAGE' };
        }
      }
      const optionItem = el.closest('.el-select-dropdown__item, .el-dropdown-menu__item, .ant-select-item, [role="option"]');
      if (optionItem) {
        const optionText = (optionItem.innerText || optionItem.textContent || '').trim();
        if (optionText && optionText.length <= 30) {
          const lit = escapeXPathLiteral(optionText);
          return {
            strategy: 'xpath',
            value: '//li[contains(@class,"el-select-dropdown__item")][contains(normalize-space(), ' + lit + ')]//img | //*[contains(@class,"el-select-dropdown__item")][contains(normalize-space(), ' + lit + ')]//img',
            element_type: 'IMAGE',
          };
        }
      }
      const selectWrap = el.closest('.el-select, .el-select__wrapper, [class*="el-select"]');
      if (selectWrap) {
        return { strategy: 'css', value: '.el-select img, .el-select__wrapper img', element_type: 'IMAGE' };
      }
    }

    const optionItem = el.closest('.el-select-dropdown__item, .el-dropdown-menu__item, .ant-select-item, [role="option"]');
    if (text && text.length >= 1 && text.length <= 30 && optionItem) {
      return { strategy: 'text', value: text, element_type: 'DROPDOWN' };
    }
    if (text && text.length >= 2 && text.length <= 30 && (tag === 'li' || tag === 'span')) {
      const inMenu = el.closest('.el-select-dropdown, .el-dropdown-menu, .ant-select-dropdown, [role="listbox"]');
      if (inMenu) {
        return { strategy: 'text', value: text, element_type: 'DROPDOWN' };
      }
    }

    const buttonEl = tag === 'button' ? el : el.closest('button');
    if (buttonEl && text && text.length <= 30) {
      const lit = escapeXPathLiteral(text);
      return {
        strategy: 'xpath',
        value: '//button[.//span[normalize-space()=' + lit + '] or normalize-space()=' + lit + ']',
        element_type: 'BUTTON'
      };
    }

    if (tag === 'a' && text && text.length <= 30) {
      return {
        strategy: 'xpath',
        value: '//a[normalize-space()=' + escapeXPathLiteral(text) + ']',
        element_type: 'LINK'
      };
    }

    const css = buildCssPath(el);
    return { strategy: 'css', value: css, element_type: element_type };
  };

  const pushEvent = (evt) => {
    try {
      const fn = window['__testhubRecordEvent'];
      if (typeof fn !== 'function') return;
      const ret = fn(evt);
      if (ret && typeof ret.then === 'function') {
        ret.catch(function () {});
      }
    } catch (err) {
      console.warn('[testhub-recorder]', err);
    }
  };

  const lastCommittedFill = new WeakMap();

  const isTextInput = (el) => {
    if (!el) return false;
    const tag = (el.tagName || '').toUpperCase();
    return tag === 'INPUT' || tag === 'TEXTAREA';
  };

  const commitFill = (el) => {
    if (!isTextInput(el)) return;
    const val = el.value || '';
    if (lastCommittedFill.get(el) === val) return;
    lastCommittedFill.set(el, val);
    const selector = buildSelector(el);
    if (!selector) return;
    const placeholder = el.getAttribute('placeholder') || '';
    const inputName = el.getAttribute('name') || '';
    const inputType = el.getAttribute('type') || '';
    let labelText = '';
    const formItem = el.closest('.el-form-item, .ant-form-item, [class*="form-item"]');
    if (formItem) {
      const labelEl = formItem.querySelector('label');
      labelText = labelEl ? (labelEl.innerText || labelEl.textContent || '').trim() : '';
    }
    pushEvent({
      action_type: 'fill',
      tag: el.tagName,
      value: val,
      placeholder: placeholder,
      name: inputName,
      input_type: inputType,
      label: labelText,
      selector: selector,
      timestamp: Date.now()
    });
  };

  const commitActiveInput = () => {
    const active = document.activeElement;
    if (isTextInput(active)) {
      commitFill(active);
    }
  };

  document.addEventListener('click', (e) => {
    commitActiveInput();
    const el = e.target;
    const selector = buildSelector(el);
    if (!selector) return;
    pushEvent({
      action_type: 'click',
      tag: el.tagName,
      text: (el.innerText || el.textContent || '').trim().slice(0, 100),
      selector: selector,
      timestamp: Date.now()
    });
  }, true);

  document.addEventListener('focusout', (e) => {
    commitFill(e.target);
  }, true);

  document.addEventListener('change', (e) => {
    commitFill(e.target);
  }, true);
}
"""


class _ActiveRecording:
    def __init__(self, page_zoom: int = DEFAULT_BROWSER_OPTIONS['page_zoom']):
        self.stop_event = threading.Event()
        self.thread = None
        self.error = None
        self.events: List[dict] = []
        self.events_lock = threading.Lock()
        self.last_url = ''
        self.page = None
        self.page_zoom = page_zoom


_ACTIVE: Dict[int, _ActiveRecording] = {}
_ACTIVE_LOCK = threading.Lock()


def _on_record_event(session_id: int, payload):
    """Playwright expose_function 回调：仅写内存，不访问 ORM"""
    active = _ACTIVE.get(session_id)
    if not active:
        logger.warning('录制事件被忽略: session=%s 不在活动列表', session_id)
        return
    try:
        if isinstance(payload, str):
            payload = json.loads(payload)
        with active.events_lock:
            if (
                payload.get('action_type') == 'fill'
                and active.events
                and active.events[-1].get('action_type') == 'fill'
                and _same_selector(active.events[-1], payload)
            ):
                active.events[-1] = payload
            else:
                active.events.append(payload)
        logger.info(
            '录制事件 session=%s #%s action=%s',
            session_id, len(active.events), payload.get('action_type'),
        )
    except Exception as err:
        logger.error('录制事件入队失败 session=%s: %s', session_id, err)


def _install_recorder_on_page(page, page_zoom: Optional[int] = None) -> None:
    """在当前页及子 frame 注入录制脚本，并应用页面缩放"""
    if page_zoom is not None:
        _apply_page_zoom(page, page_zoom)
    script = RECORDER_INIT_SCRIPT.strip()
    try:
        page.evaluate(script)
    except Exception as err:
        logger.warning('主页面注入录制脚本失败: %s', err)
    for frame in page.frames:
        if frame == page.main_frame:
            continue
        try:
            frame.evaluate(script)
        except Exception:
            pass


def _wait_recording_page_ready(page, timeout_ms: int = 20000) -> None:
    """等待 SPA 登录表单等可交互内容出现"""
    selectors = [
        'input',
        'textarea',
        'button',
        '[contenteditable="true"]',
        'a',
    ]
    deadline = time.time() + timeout_ms / 1000
    while time.time() < deadline:
        for selector in selectors:
            try:
                if page.locator(selector).count() > 0:
                    time.sleep(1)
                    return
            except Exception:
                pass
        time.sleep(0.5)


def _run_db_task(func, *args, timeout: float = 15, **kwargs):
    """在独立线程执行 Django ORM，避免 Playwright 回调污染线程上下文"""
    box: Dict[str, object] = {'error': None, 'value': None}

    def _wrapper():
        close_old_connections()
        try:
            box['value'] = func(*args, **kwargs)
        except Exception as exc:
            box['error'] = exc

    worker = threading.Thread(target=_wrapper, daemon=True)
    worker.start()
    worker.join(timeout=timeout)
    if worker.is_alive():
        raise TimeoutError('数据库操作超时')
    if box['error']:
        raise box['error']
    return box['value']


def _resolve_strategy_id(strategy: str) -> int:
    key = (strategy or 'css').lower()
    db_name = STRATEGY_NAME_MAP.get(key, 'CSS')
    obj = LocatorStrategy.objects.filter(name__iexact=db_name).first()
    if not obj:
        obj = LocatorStrategy.objects.filter(name__iexact=key).first()
    if not obj:
        obj = LocatorStrategy.objects.filter(name__iexact='CSS').first()
    if not obj:
        raise ValueError(f'未找到定位策略: {strategy}')
    return obj.id


def _default_element_name(event: dict, index: int) -> str:
    text = (event.get('text') or '').strip()
    action = event.get('action_type', 'click')
    tag = (event.get('tag') or '元素').lower()
    if text:
        return text[:30]
    if action == 'fill':
        label = (event.get('label') or '').strip()
        if label:
            return label[:30]
        placeholder = (event.get('placeholder') or '').strip()
        if placeholder:
            return placeholder[:30]
        name = (event.get('name') or '').strip()
        if name:
            return name[:30]
        if (event.get('input_type') or '').lower() == 'password':
            return '密码'
        return f'输入框{index}'
    return f'{tag}元素{index}'


def _same_selector(event_a: dict, event_b: dict) -> bool:
    sa = event_a.get('selector') or {}
    sb = event_b.get('selector') or {}
    return (
        (sa.get('strategy') or '').lower() == (sb.get('strategy') or '').lower()
        and (sa.get('value') or '') == (sb.get('value') or '')
    )


def _collapse_fill_events(events: List[dict]) -> List[dict]:
    """合并同一输入框的连续 fill，只保留最后一次输入值"""
    collapsed: List[dict] = []
    for event in events or []:
        if (
            collapsed
            and event.get('action_type') == 'fill'
            and collapsed[-1].get('action_type') == 'fill'
            and _same_selector(collapsed[-1], event)
        ):
            collapsed[-1] = event
        else:
            collapsed.append(event)
    return collapsed


def build_preview_from_events(events: List[dict], page_name: str = '') -> dict:
    """将原始录制事件转为可编辑的元素+步骤预览"""
    elements: List[dict] = []
    steps: List[dict] = []
    selector_index: Dict[str, str] = {}

    for idx, event in enumerate(_collapse_fill_events(events), start=1):
        selector = event.get('selector') or {}
        strategy = (selector.get('strategy') or 'css').lower()
        value = selector.get('value') or ''
        if not value:
            continue

        dedupe_key = f'{strategy}::{value}'
        if dedupe_key not in selector_index:
            temp_id = f'e{len(elements) + 1}'
            selector_index[dedupe_key] = temp_id
            elements.append({
                'temp_id': temp_id,
                'name': _default_element_name(event, idx),
                'description': f'录制生成 - {event.get("tag", "")}',
                'element_type': selector.get('element_type') or 'CONTAINER',
                'locator_strategy': strategy,
                'locator_strategy_id': None,
                'locator_value': value,
                'page': page_name or '录制页面',
                'wait_timeout': 5,
                'force_action': False,
                'selected': True,
                'is_new': True,
            })

        element_temp_id = selector_index[dedupe_key]
        action_type = event.get('action_type') or 'click'
        input_value = event.get('value', '') if action_type == 'fill' else ''

        element_name = next((e['name'] for e in elements if e['temp_id'] == element_temp_id), '元素')
        steps.append({
            'temp_id': f's{len(steps) + 1}',
            'element_temp_id': element_temp_id,
            'action_type': action_type,
            'input_value': input_value,
            'wait_time': 1000,
            'description': f'{action_type} {element_name}',
            'selected': True,
        })

    return {'elements': elements, 'steps': steps}


def _sync_events_to_db(session_id: int, active: _ActiveRecording):
    with active.events_lock:
        snapshot = list(active.events)
    RecordingSession.objects.filter(id=session_id).update(
        events=snapshot,
        updated_at=timezone.now(),
    )


def _finalize_recording_session(session_id: int, active: _ActiveRecording):
    with active.events_lock:
        events = list(active.events)
    rec = RecordingSession.objects.get(id=session_id)
    rec.status = 'stopped'
    rec.stopped_at = timezone.now()
    rec.events = events
    rec.preview_data = build_preview_from_events(events, rec.page_name)
    rec.save(update_fields=['status', 'stopped_at', 'events', 'preview_data', 'updated_at'])
    return rec


def _recording_worker(session_id: int):
    close_old_connections()
    active = _ACTIVE.get(session_id)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        _set_session_failed(session_id, f'Playwright 未安装: {exc}')
        return

    playwright = None
    browser = None
    flush_stop = threading.Event()
    flush_thread = None

    try:
        def _mark_recording():
            session = RecordingSession.objects.get(id=session_id)
            session.status = 'recording'
            session.error_message = ''
            session.save(update_fields=['status', 'error_message', 'updated_at'])
            return session

        session = _run_db_task(_mark_recording)

        def _flush_loop():
            while not flush_stop.is_set():
                if flush_stop.wait(1):
                    break
                try:
                    _run_db_task(_sync_events_to_db, session_id, active, timeout=5)
                except Exception as err:
                    logger.error('录制事件同步失败: %s', err)

        flush_thread = threading.Thread(
            target=_flush_loop,
            daemon=True,
            name=f'ui-recording-flush-{session_id}',
        )
        flush_thread.start()

        playwright = sync_playwright().start()
        from .browser_launch_args import get_chromium_launch_args

        browser = playwright.chromium.launch(
            headless=session.headless,
            args=get_chromium_launch_args(),
        )
        browser_opts = get_browser_options(session)
        page_zoom = browser_opts['page_zoom']
        context = browser.new_context(viewport={
            'width': browser_opts['viewport_width'],
            'height': browser_opts['viewport_height'],
        })
        context.expose_function(
            '__testhubRecordEvent',
            partial(_on_record_event, session_id),
        )
        context.add_init_script(RECORDER_INIT_SCRIPT.strip())
        page = context.new_page()
        active.page = page
        active.page_zoom = page_zoom

        ok, nav_log = navigate_page_sync(page, session.start_url)
        if not ok:
            raise RuntimeError(nav_log)

        _wait_recording_page_ready(page)
        _install_recorder_on_page(page, page_zoom)
        active.last_url = page.url
        logger.info(
            '录制就绪 session=%s url=%s zoom=%s viewport=%sx%s',
            session_id, page.url, page_zoom,
            browser_opts['viewport_width'], browser_opts['viewport_height'],
        )

        while active and not active.stop_event.is_set():
            try:
                current_url = page.url
                if current_url != active.last_url:
                    active.last_url = current_url
                    page.wait_for_timeout(800)
                    _install_recorder_on_page(page, active.page_zoom)
                # 必须用 Playwright 的 wait 驱动事件循环，time.sleep 会导致 expose_function 回调无法执行
                page.wait_for_timeout(300)
            except Exception as loop_err:
                if active.stop_event.is_set():
                    break
                logger.warning('录制循环等待异常 session=%s: %s', session_id, loop_err)
                time.sleep(0.3)

        _run_db_task(_finalize_recording_session, session_id, active)
    except Exception as exc:
        logger.exception('录制会话失败 session=%s', session_id)
        _set_session_failed(session_id, str(exc))
        if active:
            active.error = str(exc)
    finally:
        flush_stop.set()
        if flush_thread:
            flush_thread.join(timeout=3)
        try:
            if browser:
                browser.close()
        except Exception:
            pass
        try:
            if playwright:
                playwright.stop()
        except Exception:
            pass
        with _ACTIVE_LOCK:
            _ACTIVE.pop(session_id, None)
        close_old_connections()


def _set_session_failed(session_id: int, message: str):
    def _do():
        RecordingSession.objects.filter(id=session_id).update(
            status='failed',
            error_message=message,
            stopped_at=timezone.now(),
        )

    try:
        _run_db_task(_do, timeout=10)
    except Exception as err:
        logger.error('更新录制失败状态异常 session=%s: %s', session_id, err)


def start_recording_session(session: RecordingSession) -> RecordingSession:
    if session.status not in ('draft', 'failed', 'stopped'):
        raise ValueError('当前状态不可开始录制')

    session.status = 'starting'
    session.events = []
    session.preview_data = {}
    session.error_message = ''
    session.started_at = timezone.now()
    session.stopped_at = None
    session.save()

    browser_opts = get_browser_options(session)
    active = _ActiveRecording(page_zoom=browser_opts['page_zoom'])
    thread = threading.Thread(
        target=_recording_worker,
        args=(session.id,),
        daemon=True,
        name=f'ui-recording-{session.id}',
    )
    active.thread = thread
    with _ACTIVE_LOCK:
        if session.id in _ACTIVE:
            raise ValueError('录制会话已在运行')
        _ACTIVE[session.id] = active
    thread.start()
    return session


def stop_recording_session(session: RecordingSession) -> RecordingSession:
    if session.status != 'recording':
        raise ValueError('当前未在录制中')

    session.status = 'stopping'
    session.save(update_fields=['status', 'updated_at'])

    with _ACTIVE_LOCK:
        active = _ACTIVE.get(session.id)
        if active:
            active.stop_event.set()

    deadline = time.time() + 15
    while time.time() < deadline:
        session.refresh_from_db()
        if session.status in ('stopped', 'failed'):
            return session
        time.sleep(0.3)

    _set_session_failed(session.id, '停止录制超时')
    session.refresh_from_db()
    return session


def confirm_recording_import(
    session: RecordingSession,
    *,
    user,
    test_case_name: str,
    test_case_description: str = '',
    preview_data: Optional[dict] = None,
) -> Tuple[TestCase, List[Element], dict]:
    """确认导入：创建元素 + 测试用例 + 步骤"""
    preview = preview_data or session.preview_data or build_preview_from_events(session.events, session.page_name)
    elements_data = [e for e in preview.get('elements', []) if e.get('selected', True)]
    steps_data = [s for s in preview.get('steps', []) if s.get('selected', True)]

    if not steps_data:
        raise ValueError('请至少保留一个步骤')

    project = session.project
    temp_to_element: Dict[str, Element] = {}
    created_elements: List[Element] = []

    for item in elements_data:
        temp_id = item.get('temp_id')
        strategy = (item.get('locator_strategy') or 'css').lower()
        strategy_id = item.get('locator_strategy_id') or _resolve_strategy_id(strategy)

        existing = Element.objects.filter(
            project=project,
            locator_strategy_id=strategy_id,
            locator_value=item.get('locator_value', ''),
        ).first()

        if existing and not item.get('is_new', True):
            temp_to_element[temp_id] = existing
            continue

        if existing:
            temp_to_element[temp_id] = existing
            continue

        element = Element.objects.create(
            project=project,
            name=item.get('name') or f'元素_{temp_id}',
            description=item.get('description', ''),
            element_type=item.get('element_type') or 'CONTAINER',
            locator_strategy_id=strategy_id,
            locator_value=item.get('locator_value', ''),
            page=item.get('page') or session.page_name or '录制页面',
            wait_timeout=item.get('wait_timeout', 5),
            force_action=bool(item.get('force_action', False)),
            created_by=user,
        )
        temp_to_element[temp_id] = element
        created_elements.append(element)

    test_case = TestCase.objects.create(
        project=project,
        name=test_case_name,
        description=test_case_description or f'由录制会话 #{session.id} 生成',
        status='draft',
        priority='medium',
        created_by=user,
    )

    step_no = 0
    for step in steps_data:
        element = temp_to_element.get(step.get('element_temp_id'))
        if not element:
            continue
        step_no += 1
        TestCaseStep.objects.create(
            test_case=test_case,
            step_number=step_no,
            action_type=step.get('action_type') or 'click',
            element=element,
            input_value=step.get('input_value', ''),
            wait_time=step.get('wait_time', 1000),
            description=step.get('description', ''),
        )

    session.status = 'imported'
    session.preview_data = preview
    session.result_summary = {
        'test_case_id': test_case.id,
        'created_elements': [e.id for e in created_elements],
        'reused_elements': [e.id for e in temp_to_element.values() if e not in created_elements],
        'step_count': step_no,
    }
    session.save(update_fields=['status', 'preview_data', 'result_summary', 'updated_at'])

    return test_case, created_elements, session.result_summary
