#!/usr/bin/env python
"""初始化 113 管理项目的 API 测试环境变量，并更新登录接口 password 表达式。"""
import os
import sys

import django

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from django.contrib.auth import get_user_model

from apps.api_testing.models import ApiProject, ApiRequest, Environment

SM2_PUBLIC_KEY = (
    '045f4fcbd48a06871219c2266ab838193d2fb540a0c1a9f5bbe51dcf0a070dbdd7991d6eef40d89f'
    '7782e28cd75fca56e227e5881a8b61e641fd8fde863cc451ea'
)
PASSWORD_EXPR = '${sm2_encrypt({{plain_password}}, {{sm2_public_key}}, 0)}'


def _var(value: str) -> dict:
    return {'initialValue': value, 'currentValue': value}


def main():
    user = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.first()
    if not user:
        raise SystemExit('未找到用户，请先创建账号')

    project = ApiProject.objects.filter(id=2).first()
    if not project:
        project = ApiProject.objects.first()
    if not project:
        raise SystemExit('未找到 API 项目')

    variables = {
        'base_url': _var('http://192.168.40.113:9080'),
        'tenant_id': _var('320214006000'),
        'username': _var('13276288596'),
        'plain_password': _var(''),
        'sm2_public_key': _var(SM2_PUBLIC_KEY),
        'captcha_key': _var(''),
        'captcha_code': _var(''),
        'access_token': _var(''),
        'refresh_token': _var(''),
    }

    env, created = Environment.objects.update_or_create(
        project=project,
        name='113管理-测试环境',
        defaults={
            'scope': 'LOCAL',
            'variables': variables,
            'is_active': True,
            'created_by': user,
        },
    )
    if not created:
        env.variables = variables
        env.scope = 'LOCAL'
        env.is_active = True
        env.save(update_fields=['variables', 'scope', 'is_active', 'updated_at'])

    Environment.objects.filter(project=project).exclude(id=env.id).update(is_active=False)

    login_req = ApiRequest.objects.filter(id=2).first() or ApiRequest.objects.filter(
        collection__project=project,
        url__icontains='tech-auth/oauth/token',
    ).first()

    if login_req:
        login_req.url = (
            '{{base_url}}/api/tech-auth/oauth/token?tenantId={{tenant_id}}&username={{username}}'
            f'&password={PASSWORD_EXPR}&grant_type=captcha&scope=all&type=account'
        )
        login_req.params = {
            'tenantId': '{{tenant_id}}',
            'username': '{{username}}',
            'password': PASSWORD_EXPR,
            'grant_type': 'captcha',
            'scope': 'all',
            'type': 'account',
        }
        login_req.save(update_fields=['url', 'params', 'updated_at'])
        print(f'已更新登录接口: {login_req.id} {login_req.name}')

    print(f'环境已{"创建" if created else "更新"}: id={env.id}, name={env.name}, project={project.id}')
    print('请在环境变量 plain_password 中填写明文密码，并在 captcha_key/captcha_code 填入验证码后调试。')


if __name__ == '__main__':
    main()
