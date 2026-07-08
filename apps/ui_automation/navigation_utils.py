"""
UI 自动化页面导航工具
针对 SPA / 登录页等加载较慢、长连接较多的场景，避免 networkidle 导致超时。
"""
import os
import platform
import time
import asyncio
from typing import Tuple

# 默认 60 秒，可通过环境变量 UI_AUTOMATION_NAV_TIMEOUT_MS 调整
DEFAULT_NAV_TIMEOUT_MS = int(os.getenv('UI_AUTOMATION_NAV_TIMEOUT_MS', '60000'))


def get_extra_wait_seconds() -> int:
    """SPA 渲染额外等待（Linux 无头模式略长）"""
    return 3 if platform.system() == 'Linux' else 2


def navigate_page_sync(page, url: str, timeout_ms: int = None) -> Tuple[bool, str]:
    """
    Playwright 同步 API 导航。
    优先 domcontentloaded，失败再尝试 load（不用 networkidle，避免长轮询页面永不空闲）。
    """
    timeout_ms = timeout_ms or DEFAULT_NAV_TIMEOUT_MS
    extra_wait = get_extra_wait_seconds()
    last_error = None

    for wait_until in ('domcontentloaded', 'load'):
        try:
            page.goto(url, wait_until=wait_until, timeout=timeout_ms)
            time.sleep(extra_wait)
            return True, (
                f"✓ 成功导航到: {url}\n"
                f"  - 等待策略: {wait_until}（超时 {timeout_ms}ms + 额外 {extra_wait}s）"
            )
        except Exception as exc:
            last_error = exc

    return False, f"✗ 导航失败: {url}\n  - 错误: {str(last_error)}"


async def navigate_page_async(page, url: str, timeout_ms: int = None) -> Tuple[bool, str]:
    """Playwright 异步 API 导航"""
    timeout_ms = timeout_ms or DEFAULT_NAV_TIMEOUT_MS
    extra_wait = get_extra_wait_seconds()
    last_error = None

    for wait_until in ('domcontentloaded', 'load'):
        try:
            await page.goto(url, wait_until=wait_until, timeout=timeout_ms)
            await asyncio.sleep(extra_wait)
            return True, (
                f"✓ 成功导航到: {url}\n"
                f"  - 等待策略: {wait_until}（超时 {timeout_ms}ms + 额外 {extra_wait}s）"
            )
        except Exception as exc:
            last_error = exc

    return False, f"✗ 导航失败: {url}\n  - 错误: {str(last_error)}"


def navigate_selenium_driver(driver, url: str) -> Tuple[bool, str]:
    """Selenium WebDriver 导航"""
    from selenium.webdriver.support.ui import WebDriverWait

    try:
        driver.set_page_load_timeout(max(30, DEFAULT_NAV_TIMEOUT_MS // 1000))
        driver.get(url)
        wait_seconds = max(30, DEFAULT_NAV_TIMEOUT_MS // 1000)
        try:
            WebDriverWait(driver, wait_seconds).until(
                lambda d: d.execute_script("return document.readyState") in ("interactive", "complete")
            )
        except Exception:
            pass

        extra_wait = get_extra_wait_seconds()
        time.sleep(extra_wait)
        return True, (
            f"✓ 成功导航到: {url}\n"
            f"  - 等待页面加载完成（最长 {wait_seconds}s + 额外 {extra_wait}s）"
        )
    except Exception as exc:
        return False, f"✗ 导航失败: {url}\n  - 错误: {str(exc)}"
