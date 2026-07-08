"""本地快筛冒烟测试（不调 AI）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')

import django
django.setup()

from apps.api_testing.recorder_service import filter_events_by_intent

BASE = 'https://586-gateway-pub.laifuyun.com'
EVENTS = [
    {'id': 1, 'order': 1, 'method': 'POST', 'url': f'{BASE}/auth/login', 'status_code': 200},
    {'id': 2, 'order': 2, 'method': 'POST', 'url': f'{BASE}/mail/save', 'status_code': 200},
    {'id': 3, 'order': 3, 'method': 'GET', 'url': f'{BASE}/mail/search', 'status_code': 200},
    {'id': 99, 'order': 4, 'method': 'GET', 'url': f'{BASE}/static/app.js', 'status_code': 200},
]


class _NoAIUser:
    pass


def main():
    # user=None 且无 AI 配置时走 keyword
    r = filter_events_by_intent(EVENTS, 'login -> mail -> search', user=None)
    print('method:', r.get('method'))
    print('ids:', r.get('matched_event_ids'))
    assert r.get('matched_event_ids') == [1, 2, 3], r
    print('OK')


if __name__ == '__main__':
    main()
