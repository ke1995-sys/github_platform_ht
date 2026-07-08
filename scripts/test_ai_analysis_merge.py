"""AI 分析合并逻辑冒烟测试。"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')

import django
django.setup()

from apps.api_testing.recording_analysis import (
    merge_ai_result,
    apply_target_value,
    assess_recording_quality,
)

BASE = 'https://586-gateway-pub.laifuyun.com'
EVENTS = [
    {
        'id': 1, 'order': 1, 'method': 'POST', 'url': f'{BASE}/auth/login',
        'headers': [{'key': 'Content-Type', 'value': 'application/json', 'enabled': True}],
        'body': {'type': 'json', 'data': {'user': 'a@b.com', 'pass': 'x' * 80}},
        'status_code': 200,
        'response_body': json.dumps({'code': 0, 'data': {'accessToken': {'value': 'tok1'}}}),
    },
    {
        'id': 2, 'order': 2, 'method': 'POST', 'url': f'{BASE}/mail/save',
        'headers': [
            {'key': 'Authorization', 'value': 'Bearer tok1', 'enabled': True},
        ],
        'body': {'type': 'json', 'data': {'subject': '测试', 'enterpriseId': 'E123'}},
        'status_code': 200,
        'response_body': json.dumps({'code': 0, 'data': {'taskId': 'mail-1'}}),
    },
]

AI_PAYLOAD = {
    'quality_issues': [],
    'step_links': [
        {'from_event_id': 1, 'to_event_id': 2, 'variable': 'accessToken', 'used_in': 'header.Authorization'},
    ],
    'enrichments': [
        {
            'event_id': 1,
            'name': '登录',
            'variable_extractors': [
                {'name': 'accessToken', 'type': 'json_path', 'expression': '$.data.accessToken.value', 'enabled': True},
            ],
            'parameterize': [
                {'target': 'body.data.user', 'value': '{{username}}'},
                {'target': 'body.data.pass', 'value': '{{password}}'},
            ],
        },
        {
            'event_id': 2,
            'name': '发邮件',
            'variable_extractors': [
                {'name': 'mailId', 'type': 'json_path', 'expression': '$.data.taskId', 'enabled': True},
            ],
            'field_bindings': [
                {'target': 'header.Authorization', 'value': 'Bearer {{accessToken}}', 'from_event_id': 1},
                {'target': 'body.data.enterpriseId', 'value': '{{enterpriseId}}'},
            ],
        },
    ],
    'dependencies': [],
    'suggestions': ['绑定测试环境'],
}


def main():
    step = {'headers': [], 'body': {'type': 'json', 'data': {}}}
    assert apply_target_value(step, 'header.Authorization', 'Bearer {{accessToken}}')
    assert step['headers'][0]['value'] == 'Bearer {{accessToken}}'

    result = merge_ai_result(EVENTS, BASE, AI_PAYLOAD)
    s1, s2 = result['steps']
    assert s1['body']['data']['user'] == '{{username}}'
    assert s2['headers'][0]['value'] == 'Bearer {{accessToken}}'
    assert s2['body']['data']['enterpriseId'] == '{{enterpriseId}}'
    assert s2['ai_insight']['bindings_applied']
    assert result['dependencies']
    print('quality:', assess_recording_quality(EVENTS))
    print('deps:', result['dependencies'])
    print('step2 bindings:', s2['ai_insight']['bindings_applied'])
    print('OK')


if __name__ == '__main__':
    main()
