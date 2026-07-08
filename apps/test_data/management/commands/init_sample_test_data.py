"""初始化示例测试数据：本地 TestHub 库连接 + 三种参数数据源。"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.test_data.crypto_utils import encrypt_secret
from apps.test_data.data_source_service import fetch_data_rows
from apps.test_data.db_executor import test_connection
from apps.test_data.models import DatabaseConnection, ParameterDataSource

User = get_user_model()


class Command(BaseCommand):
    help = '创建 TestHub 本地库连接及 JSON / CSV / SQL 示例参数数据源'

    def handle(self, *args, **options):
        owner = User.objects.filter(is_superuser=True).first() or User.objects.first()
        if not owner:
            self.stderr.write(self.style.ERROR('未找到用户，请先创建管理员账号'))
            return

        db = settings.DATABASES['default']
        conn, created = DatabaseConnection.objects.update_or_create(
            name='TestHub 本地库',
            created_by=owner,
            defaults={
                'description': 'TestHub 项目本地 MySQL，用于 SQL 参数数据源与 DB 断言',
                'db_type': 'mysql',
                'host': db['HOST'],
                'port': int(db['PORT']),
                'database': db['NAME'],
                'username': db['USER'],
                'password_encrypted': encrypt_secret(db['PASSWORD']),
                'is_active': True,
            },
        )
        ok, msg = test_connection(conn)
        self.stdout.write(f"{'创建' if created else '更新'}数据库连接: {conn.name} — 测试: {msg}")

        json_src, _ = ParameterDataSource.objects.update_or_create(
            name='登录账号-JSON',
            created_by=owner,
            defaults={
                'description': '内联 JSON 示例，用例中可用 {{username}}、{{password}}、{{email}}',
                'source_type': ParameterDataSource.SOURCE_INLINE_JSON,
                'inline_content': (
                    '[{"username":"demo1","password":"Pass123!","email":"demo1@test.com"},'
                    '{"username":"demo2","password":"Pass456!","email":"demo2@test.com"}]'
                ),
                'max_rows': 100,
                'is_active': True,
            },
        )
        self._preview(json_src)

        csv_src, _ = ParameterDataSource.objects.update_or_create(
            name='登录账号-CSV',
            created_by=owner,
            defaults={
                'description': 'CSV 示例，首行为表头，列名即变量名',
                'source_type': ParameterDataSource.SOURCE_CSV,
                'csv_content': (
                    'username,password,email\n'
                    'demo1,Pass123!,demo1@test.com\n'
                    'demo2,Pass456!,demo2@test.com'
                ),
                'csv_has_header': True,
                'max_rows': 100,
                'is_active': True,
            },
        )
        self._preview(csv_src)

        sql_src, _ = ParameterDataSource.objects.update_or_create(
            name='平台用户-SQL',
            created_by=owner,
            defaults={
                'description': '从 users_user 表读取活跃用户，变量 user_id / username / email',
                'source_type': ParameterDataSource.SOURCE_SQL,
                'connection': conn,
                'query_sql': (
                    'SELECT id AS user_id, username, email '
                    'FROM users_user WHERE is_active = 1 LIMIT 10'
                ),
                'max_rows': 10,
                'is_active': True,
            },
        )
        self._preview(sql_src)

        self.stdout.write(self.style.SUCCESS('示例测试数据已就绪，请在「测试数据中心」刷新页面查看'))

    def _preview(self, source):
        rows = fetch_data_rows(source)
        self.stdout.write(f"  {source.name} ({source.source_type}): {len(rows)} 行 — 首行 {rows[0] if rows else {}}")
