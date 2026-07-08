"""Shared helpers for unstable Element Plus locators (el-id-*)."""
import re

UNSTABLE_EL_ID_RE = re.compile(r'(?:#)?el-id-\d+', re.I)
GENERIC_ELEMENT_NAME_RE = re.compile(
    r'^(输入框|元素|button|div|span|li|a|img|label|p)(\d+)?$|^.+元素\d+$',
    re.I,
)


def is_unstable_el_id_locator(locator_value: str) -> bool:
    return bool(locator_value and UNSTABLE_EL_ID_RE.search(locator_value))


def is_fallback_text_name(name: str) -> bool:
    text = (name or '').strip()
    if not text or text == '未知元素':
        return False
    if len(text) > 30:
        return False
    if GENERIC_ELEMENT_NAME_RE.match(text):
        return False
    if text.endswith('元素') and text[:-2].isdigit():
        return False
    if '输入' in text and len(text) <= 8:
        return False
    return True


def _click_visible_candidates(page, candidates, timeout_ms: int) -> bool:
    per_try = min(max(timeout_ms // 3, 2000), 5000)
    try:
        count = candidates.count()
    except Exception:
        return False
    for index in range(count):
        try:
            candidate = candidates.nth(index)
            if candidate.is_visible():
                candidate.click(timeout=per_try)
                return True
        except Exception:
            continue
    return False


def click_by_visible_text_sync(page, text: str, timeout_ms: int = 5000) -> bool:
    """Click dropdown/menu item or visible text (Playwright sync API)."""
    text = (text or '').strip()
    if not is_fallback_text_name(text):
        return False

    dropdown_items = page.locator('li.el-select-dropdown__item').filter(has_text=text)
    if _click_visible_candidates(page, dropdown_items, timeout_ms):
        return True

    menu_items = page.locator('.el-dropdown-menu__item, .ant-select-item, [role="option"]').filter(has_text=text)
    if _click_visible_candidates(page, menu_items, timeout_ms):
        return True

    try:
        role_options = page.get_by_role('option', name=text)
        if _click_visible_candidates(page, role_options, timeout_ms):
            return True
    except Exception:
        pass

    text_matches = page.get_by_text(text, exact=True)
    return _click_visible_candidates(page, text_matches, timeout_ms)


async def click_by_visible_text_async(page, text: str, timeout_ms: int = 5000) -> bool:
    """Click dropdown/menu item or visible text (Playwright async API)."""
    text = (text or '').strip()
    if not is_fallback_text_name(text):
        return False

    dropdown_items = page.locator('li.el-select-dropdown__item').filter(has_text=text)
    if await _click_visible_candidates_async(page, dropdown_items, timeout_ms):
        return True

    menu_items = page.locator('.el-dropdown-menu__item, .ant-select-item, [role="option"]').filter(has_text=text)
    if await _click_visible_candidates_async(page, menu_items, timeout_ms):
        return True

    try:
        role_options = page.get_by_role('option', name=text)
        if await _click_visible_candidates_async(page, role_options, timeout_ms):
            return True
    except Exception:
        pass

    text_matches = page.get_by_text(text, exact=True)
    return await _click_visible_candidates_async(page, text_matches, timeout_ms)


async def _click_visible_candidates_async(page, candidates, timeout_ms: int) -> bool:
    per_try = min(max(timeout_ms // 3, 2000), 5000)
    try:
        count = await candidates.count()
    except Exception:
        return False
    for index in range(count):
        try:
            candidate = candidates.nth(index)
            if await candidate.is_visible():
                await candidate.click(timeout=per_try)
                return True
        except Exception:
            continue
    return False
