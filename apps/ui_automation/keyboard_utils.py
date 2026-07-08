"""键盘操作工具：Playwright 与 Selenium 按键格式转换"""

from selenium.webdriver.common.keys import Keys

# Playwright 风格的按键名（locator.press / page.keyboard.press）
PLAYWRIGHT_KEY_NAMES = {
    'Enter', 'Tab', 'Escape', 'Backspace', 'Delete', 'Space',
    'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight',
    'Home', 'End', 'PageUp', 'PageDown', 'Insert',
    'F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8', 'F9', 'F10', 'F11', 'F12',
}

SELENIUM_SINGLE_KEY_MAP = {
    'Enter': Keys.ENTER,
    'Tab': Keys.TAB,
    'Escape': Keys.ESCAPE,
    'Backspace': Keys.BACKSPACE,
    'Delete': Keys.DELETE,
    'Space': Keys.SPACE,
    'ArrowUp': Keys.ARROW_UP,
    'ArrowDown': Keys.ARROW_DOWN,
    'ArrowLeft': Keys.ARROW_LEFT,
    'ArrowRight': Keys.ARROW_RIGHT,
    'Home': Keys.HOME,
    'End': Keys.END,
    'PageUp': Keys.PAGE_UP,
    'PageDown': Keys.PAGE_DOWN,
    'Insert': Keys.INSERT,
    'F1': Keys.F1,
    'F2': Keys.F2,
    'F3': Keys.F3,
    'F4': Keys.F4,
    'F5': Keys.F5,
    'F6': Keys.F6,
    'F7': Keys.F7,
    'F8': Keys.F8,
    'F9': Keys.F9,
    'F10': Keys.F10,
    'F11': Keys.F11,
    'F12': Keys.F12,
}

MODIFIER_MAP = {
    'control': Keys.CONTROL,
    'ctrl': Keys.CONTROL,
    'shift': Keys.SHIFT,
    'alt': Keys.ALT,
    'meta': Keys.COMMAND,
    'command': Keys.COMMAND,
}


def normalize_key_combo(key_combo: str) -> str:
    return (key_combo or '').strip()


def is_copy_or_cut(key_combo: str) -> bool:
    normalized = normalize_key_combo(key_combo).replace(' ', '').lower()
    return normalized in {'control+c', 'ctrl+c', 'control+x', 'ctrl+x'}


def to_selenium_key_sequence(key_combo: str) -> str:
    """将 Playwright 风格组合键转为 Selenium send_keys 字符串。"""
    key_combo = normalize_key_combo(key_combo)
    if not key_combo:
        return ''

    if '+' not in key_combo:
        return SELENIUM_SINGLE_KEY_MAP.get(key_combo, key_combo)

    parts = [part.strip() for part in key_combo.split('+') if part.strip()]
    sequence = ''
    main_key = ''

    for part in parts:
        lower = part.lower()
        if lower in MODIFIER_MAP:
            sequence += MODIFIER_MAP[lower]
        else:
            main_key = part

    if main_key:
        mapped = SELENIUM_SINGLE_KEY_MAP.get(main_key)
        sequence += mapped if mapped is not None else main_key.lower()

    return sequence
