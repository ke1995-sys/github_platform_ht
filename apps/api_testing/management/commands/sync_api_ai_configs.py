"""同步平台 AI 配置到接口测试"""
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

from apps.api_testing.ai_config_sync import sync_ai_configs_from_platform


class Command(BaseCommand):
    help = '从需求分析等模块同步 AI 配置到接口测试 4 种角色'

    def add_arguments(self, parser):
        parser.add_argument('--username', default='admin')

    def handle(self, *args, **options):
        user = get_user_model().objects.filter(username=options['username']).first()
        if not user:
            self.stderr.write(self.style.ERROR(f'用户不存在: {options["username"]}'))
            return
        configs = sync_ai_configs_from_platform(user, activate=True)
        self.stdout.write(self.style.SUCCESS(f'已同步 {len(configs)} 条配置'))
        for c in configs:
            self.stdout.write(f'  - {c.name} ({c.get_role_display()}) active={c.is_active}')
