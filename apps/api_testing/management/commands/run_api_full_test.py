"""端到端验证：P0 变量链路 + 智能场景 + AI 配置同步"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.api_testing.ai_config_sync import sync_ai_configs_from_platform
from apps.api_testing.models import ApiProject, TestSuite
from apps.api_testing.scenario_generator import generate_builtin_project_scenario
from apps.api_testing.utils import execute_test_suite


class Command(BaseCommand):
    help = '运行接口测试全链路验证'

    def add_arguments(self, parser):
        parser.add_argument('--username', default='admin')
        parser.add_argument('--password', default='admin123')
        parser.add_argument('--base-url', default='http://127.0.0.1:8000')

    def handle(self, *args, **options):
        User = get_user_model()
        user = User.objects.filter(username=options['username']).first()
        if not user:
            self.stderr.write(self.style.ERROR('用户不存在'))
            return
        user.set_password(options['password'])
        user.save()

        self.stdout.write('1) 同步 AI 配置...')
        try:
            configs = sync_ai_configs_from_platform(user, activate=True)
            self.stdout.write(self.style.SUCCESS(f'   同步 {len(configs)} 条'))
        except Exception as exc:
            self.stdout.write(self.style.WARNING(f'   跳过 AI 同步: {exc}'))

        project, _ = ApiProject.objects.get_or_create(
            name='P0变量链路验证',
            owner=user,
            defaults={'description': '全链路测试', 'project_type': 'HTTP', 'status': 'IN_PROGRESS'},
        )

        self.stdout.write('2) 生成内置智能场景...')
        suite = generate_builtin_project_scenario(
            user=user, project=project, base_url=options['base_url']
        )
        env = suite.environment
        if env:
            env.variables['password'] = options['password']
            env.save(update_fields=['variables', 'updated_at'])

        self.stdout.write('3) 执行测试套件...')
        result = execute_test_suite(suite, env, user)
        passed = result.get('passed_count', 0)
        failed = result.get('failed_count', 0)
        self.stdout.write(self.style.SUCCESS(f'   通过 {passed} / 失败 {failed}'))
        for row in result.get('results', []):
            mark = 'PASS' if row.get('passed') else 'FAIL'
            self.stdout.write(f'   [{mark}] {row.get("name")} extracted={row.get("extracted_variables", [])}')

        if failed == 0:
            self.stdout.write(self.style.SUCCESS('全链路验证通过'))
        else:
            self.stderr.write(self.style.ERROR('全链路验证存在失败步骤'))
