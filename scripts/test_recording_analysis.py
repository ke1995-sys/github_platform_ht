"""Quick smoke test for recording_analysis pipeline."""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')

import django
django.setup()

from apps.api_testing.recording_analysis import analyze_with_rules, merge_ai_result

BASE = 'https://586-gateway-pub.laifuyun.com'

SAMPLE_EVENTS = [
    {
        'id': 1,
        'order': 1,
        'method': 'POST',
        'url': f'{BASE}/auth/login',
        'headers': [{'key': 'Content-Type', 'value': 'application/json', 'enabled': True}],
        'body': {'type': 'json', 'data': {'user': 'test@x.com', 'pass': 'x' * 80}},
        'status_code': 200,
        'response_body': json.dumps({'code': 0, 'data': {'accessToken': {'value': 'tok_abc123'}}}),
    },
    {
        'id': 2,
        'order': 2,
        'method': 'POST',
        'url': f'{BASE}/mail/save',
        'headers': [
            {'key': 'Authorization', 'value': 'Bearer tok_abc123', 'enabled': True},
            {'key': 'Content-Type', 'value': 'application/json', 'enabled': True},
        ],
        'body': {'type': 'json', 'data': {'subject': '测试邮件主题', 'sendMailInfo': {'subject': '测试邮件主题'}}},
        'status_code': 200,
        'response_body': json.dumps({'code': 0, 'data': {'taskId': 'mail-999'}}),
    },
    {
        'id': 3,
        'order': 3,
        'method': 'GET',
        'url': f'{BASE}/mail/search?subject=测试邮件主题',
        'headers': [{'key': 'Authorization', 'value': 'Bearer tok_abc123', 'enabled': True}],
        'body': {},
        'status_code': 200,
        'response_body': json.dumps({'code': 0, 'data': {'list': [{'id': 'mail-999'}]}}),
    },
]

def main():
    result = analyze_with_rules(SAMPLE_EVENTS, BASE)
    print('=== Rules analysis ===')
    print('steps:', len(result['steps']))
    print('dependencies:', result['dependencies'])
    for i, s in enumerate(result['steps']):
        print(f"\n--- Step {i+1}: {s['name']} ---")
        print('url:', s['url'])
        print('body data:', json.dumps((s.get('body') or {}).get('data'), ensure_ascii=False)[:200])
        print('headers auth:', [h for h in s.get('headers', []) if h.get('key', '').lower() == 'authorization'])
        print('extractors:', s.get('variable_extractors'))
        print('assertions:', s.get('assertions'))

    # Simulate bad AI output (old format with wrong paths)
    ai_bad = {
        'enrichments': [
            {
                'event_id': 1,
                'name': '登录',
                'variable_extractors': [{'name': 'accessToken', 'type': 'json_path', 'expression': '$.data.accessToken', 'enabled': True}],
                'assertions': [{'name': 'token', 'type': 'json_path_exists', 'expected': '$.data.value'}],
            }
        ],
        'dependencies': ['步骤2 依赖 accessToken'],
        'suggestions': [],
    }
    merged = merge_ai_result(SAMPLE_EVENTS, BASE, ai_bad)
    print('\n=== Merge AI (bad paths filtered) ===')
    print('step1 extractors:', merged['steps'][0].get('variable_extractors'))
    print('step1 assertions:', merged['steps'][0].get('assertions'))
    print('warnings sample:', (merged.get('warnings') or [])[:5])

if __name__ == '__main__':
    main()
