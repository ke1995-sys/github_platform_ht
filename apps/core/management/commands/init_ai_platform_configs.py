"""从环境变量一键初始化全平台 AI 模型配置（OpenRouter + 国内可用 DeepSeek）。"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.api_testing.models import AIServiceConfig
from apps.core.ai_platform_defaults import (
    AIMODEL_ROLE_PRESETS,
    API_TESTING_ROLE_PRESETS,
    get_api_testing_model_name,
    get_openrouter_api_key,
    get_openrouter_base_url,
    resolve_model_name,
)
from apps.requirement_analysis.models import AIModelConfig


class Command(BaseCommand):
    help = (
        '初始化需求分析 / 配置中心 / 接口测试 的 AI 模型配置。'
        '需设置环境变量 OPENROUTER_API_KEY，或传入 --api-key。'
    )

    def add_arguments(self, parser):
        parser.add_argument('--username', default='admin', help='配置归属用户，默认 admin')
        parser.add_argument('--api-key', default='', help='OpenRouter API Key（优先于环境变量）')
        parser.add_argument('--base-url', default='', help='OpenRouter Base URL')
        parser.add_argument('--dry-run', action='store_true', help='仅打印将写入的配置，不写库')

    def handle(self, *args, **options):
        user = get_user_model().objects.filter(username=options['username']).first()
        if not user:
            self.stderr.write(self.style.ERROR(f'用户不存在: {options["username"]}'))
            return

        api_key = get_openrouter_api_key(options['api_key'])
        if not api_key:
            self.stderr.write(self.style.ERROR(
                '未提供 API Key。请设置环境变量 OPENROUTER_API_KEY 或使用 --api-key'
            ))
            return

        base_url = get_openrouter_base_url(options['base_url'])
        dry_run = options['dry_run']

        self.stdout.write(f'Base URL: {base_url}')
        self.stdout.write(f'用户: {user.username}')
        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN — 不会写入数据库'))

        with transaction.atomic():
            ai_configs = self._upsert_ai_model_configs(user, api_key, base_url, dry_run)
            api_configs = self._upsert_api_service_configs(user, api_key, base_url, dry_run)
            if dry_run:
                transaction.set_rollback(True)

        self.stdout.write(self.style.SUCCESS(
            f'AIModelConfig: {len(ai_configs)} 条；AIServiceConfig: {len(api_configs)} 条'
        ))
        for cfg in ai_configs:
            self.stdout.write(f'  [AIModel] {cfg.role} -> {cfg.model_name} (active={cfg.is_active})')
        for cfg in api_configs:
            self.stdout.write(f'  [API AI] {cfg.role} -> {cfg.model_name} (active={cfg.is_active})')

    def _upsert_ai_model_configs(self, user, api_key, base_url, dry_run):
        results = []
        for preset in AIMODEL_ROLE_PRESETS:
            model_name = resolve_model_name(preset['model_env'])
            self.stdout.write(f'  准备 AIModelConfig role={preset["role"]} model={model_name}')

            if dry_run:
                continue

            AIModelConfig.objects.filter(role=preset['role'], is_active=True).exclude(
                created_by=user
            ).update(is_active=False)

            existing = list(
                AIModelConfig.objects.filter(
                    created_by=user, role=preset['role']
                ).order_by('-updated_at', '-id')
            )

            field_values = {
                'name': preset['name'],
                'model_type': preset['model_type'],
                'api_key': api_key,
                'base_url': base_url,
                'model_name': model_name,
                'max_tokens': preset['max_tokens'],
                'temperature': preset['temperature'],
                'top_p': preset['top_p'],
                'is_active': True,
            }

            if existing:
                config = existing[0]
                for key, value in field_values.items():
                    setattr(config, key, value)
                config.save()
                duplicate_ids = [item.id for item in existing[1:]]
                if duplicate_ids:
                    AIModelConfig.objects.filter(id__in=duplicate_ids).update(is_active=False)
                    self.stdout.write(
                        self.style.WARNING(
                            f'    已合并 {len(duplicate_ids)} 条重复 {preset["role"]} 配置（保留 id={config.id}）'
                        )
                    )
            else:
                config = AIModelConfig.objects.create(
                    created_by=user,
                    role=preset['role'],
                    **field_values,
                )
            results.append(config)
        return results

    def _upsert_api_service_configs(self, user, api_key, base_url, dry_run):
        model_name = get_api_testing_model_name()
        results = []
        for preset in API_TESTING_ROLE_PRESETS:
            config_name = f'OpenRouter-DeepSeek-{preset["name"]}'
            self.stdout.write(f'  准备 AIServiceConfig role={preset["role"]} model={model_name}')

            if dry_run:
                continue

            existing = list(
                AIServiceConfig.objects.filter(
                    created_by=user, role=preset['role']
                ).order_by('-updated_at', '-id')
            )

            field_values = {
                'name': config_name,
                'service_type': 'other',
                'api_key': api_key,
                'base_url': base_url,
                'model_name': model_name,
                'max_tokens': 4096,
                'temperature': preset['temperature'],
                'is_active': True,
            }

            if existing:
                config = existing[0]
                for key, value in field_values.items():
                    setattr(config, key, value)
                config.save()
                duplicate_ids = [item.id for item in existing[1:]]
                if duplicate_ids:
                    AIServiceConfig.objects.filter(id__in=duplicate_ids).update(is_active=False)
            else:
                config = AIServiceConfig.objects.create(
                    created_by=user,
                    role=preset['role'],
                    **field_values,
                )

            AIServiceConfig.objects.filter(
                created_by=user, role=preset['role']
            ).exclude(id=config.id).update(is_active=False)
            results.append(config)

        return results
