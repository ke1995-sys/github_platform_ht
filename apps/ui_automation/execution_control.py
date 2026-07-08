"""UI 自动化：单用例 / 套件运行停止信号。"""
import threading
from typing import Callable, Optional

CASE_RUN_STOP_EVENTS = {}
SUITE_RUN_STOP_EVENTS = {}


def register_case_run(test_case_id: int) -> threading.Event:
    event = threading.Event()
    CASE_RUN_STOP_EVENTS[int(test_case_id)] = event
    return event


def unregister_case_run(test_case_id: int) -> None:
    CASE_RUN_STOP_EVENTS.pop(int(test_case_id), None)


def stop_case_run(test_case_id: int) -> bool:
    event = CASE_RUN_STOP_EVENTS.get(int(test_case_id))
    if not event:
        return False
    event.set()
    return True


def should_stop_case(test_case_id: int) -> bool:
    event = CASE_RUN_STOP_EVENTS.get(int(test_case_id))
    return bool(event and event.is_set())


def register_suite_run(test_suite_id: int) -> threading.Event:
    event = threading.Event()
    SUITE_RUN_STOP_EVENTS[int(test_suite_id)] = event
    return event


def unregister_suite_run(test_suite_id: int) -> None:
    SUITE_RUN_STOP_EVENTS.pop(int(test_suite_id), None)


def stop_suite_run(test_suite_id: int) -> bool:
    event = SUITE_RUN_STOP_EVENTS.get(int(test_suite_id))
    if not event:
        return False
    event.set()
    return True


def should_stop_suite(test_suite_id: int) -> bool:
    event = SUITE_RUN_STOP_EVENTS.get(int(test_suite_id))
    return bool(event and event.is_set())


def make_case_stop_checker(test_case_id: int) -> Callable[[], bool]:
    return lambda: should_stop_case(test_case_id)


def make_suite_stop_checker(test_suite_id: int) -> Callable[[], bool]:
    return lambda: should_stop_suite(test_suite_id)
