"""
初始化 P0 步骤间变量传递验证数据：项目 CRUD 链路测试套件
"""
from datetime import date

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.api_testing.models import (
    ApiCollection,
    ApiProject,
    ApiRequest,
    Environment,
    TestSuite,
    TestSuiteRequest,
)

AUTH_HEADERS = [
    {'key': 'Authorization', 'value': 'Bearer {{accessToken}}', 'enabled': True, 'description': 'JWT'},
    {'key': 'Content-Type', 'value': 'application/json', 'enabled': True, 'description': ''},
]


class Command(BaseCommand):
    help = '创建 P0 变量链路验证示例：登录 -> 创建项目 -> 查询 -> 修改 -> 删除'

    def add_arguments(self, parser):
        parser.add_argument('--username', default='admin', help='用于创建示例数据的用户（默认 admin）')
        parser.add_argument('--base-url', default='http://127.0.0.1:8000', help='接口基础地址')
        parser.add_argument('--password', default='admin123', help='登录密码（写入环境变量）')
        parser.add_argument('--force', action='store_true', help='若示例已存在则先删除后重建')

    def handle(self, *args, **options):
        User = get_user_model()
        username = options['username']
        base_url = options['base_url'].rstrip('/')
        password = options['password']

        user = User.objects.filter(username=username).first()
        if not user:
            self.stderr.write(self.style.ERROR(f'用户不存在: {username}'))
            return

        project_name = 'P0变量链路验证'
        suite_name = '项目CRUD链路验证'

        if options['force']:
            TestSuite.objects.filter(name=suite_name, project__name=project_name).delete()
            ApiProject.objects.filter(name=project_name, owner=user).delete()

        project, created = ApiProject.objects.get_or_create(
            name=project_name,
            owner=user,
            defaults={
                'description': '用于验证测试套件步骤间变量传递（P0）',
                'project_type': 'HTTP',
                'status': 'IN_PROGRESS',
                'start_date': date.today(),
            },
        )

        environment, env_created = Environment.objects.get_or_create(
            name='P0本地环境',
            scope='LOCAL',
            project=project,
            defaults={
                'variables': {
                    'base_url': base_url,
                    'username': username,
                    'password': password,
                },
                'is_active': True,
                'created_by': user,
            },
        )
        if not env_created:
            environment.variables = {
                'base_url': base_url,
                'username': username,
                'password': password,
            }
            environment.is_active = True
            environment.save(update_fields=['variables', 'is_active', 'updated_at'])

        collection, _ = ApiCollection.objects.get_or_create(
            project=project,
            name='项目管理链路',
            parent=None,
            defaults={'description': '登录 + 项目 CRUD 链路', 'order': 1},
        )

        request_defs = [
            {
                'name': '1-用户登录',
                'method': 'POST',
                'url': '{{base_url}}/api/auth/login/',
                'headers': [{'key': 'Content-Type', 'value': 'application/json', 'enabled': True}],
                'body': {
                    'type': 'json',
                    'data': {'username': '{{username}}', 'password': '{{password}}'},
                },
                'variable_extractors': [
                    {'name': 'accessToken', 'type': 'json_path', 'expression': '$.access', 'enabled': True},
                ],
                'assertions': [
                    {'name': '登录成功', 'type': 'status_code', 'expected': 200},
                ],
                'order': 1,
            },
            {
                'name': '2-创建项目',
                'method': 'POST',
                'url': '{{base_url}}/api/projects/',
                'headers': AUTH_HEADERS,
                'body': {
                    'type': 'json',
                    'data': {
                        'name': 'P0测试项目_${random_string(6,all,1)}',
                        'description': 'P0链路自动创建',
                        'status': 'active',
                    },
                },
                'variable_extractors': [
                    {'name': 'projectName', 'type': 'json_path', 'expression': '$.name', 'enabled': True},
                ],
                'assertions': [
                    {'name': '创建成功', 'type': 'status_code', 'expected': 201},
                ],
                'order': 2,
            },
            {
                'name': '3-查询项目列表获取ID',
                'method': 'GET',
                'url': '{{base_url}}/api/projects/',
                'headers': AUTH_HEADERS,
                'body': {'type': 'none', 'data': {}},
                'params': {'search': '{{projectName}}'},
                'variable_extractors': [
                    {'name': 'projectId', 'type': 'json_path', 'expression': '$.results[0].id', 'enabled': True},
                ],
                'assertions': [
                    {'name': '列表查询成功', 'type': 'status_code', 'expected': 200},
                    {'name': '找到项目', 'type': 'json_path', 'json_path': '$.results[0].name', 'expected': '{{projectName}}'},
                ],
                'order': 3,
            },
            {
                'name': '4-查询项目详情',
                'method': 'GET',
                'url': '{{base_url}}/api/projects/{{projectId}}/',
                'headers': AUTH_HEADERS,
                'body': {'type': 'none', 'data': {}},
                'variable_extractors': [],
                'assertions': [
                    {'name': '查询成功', 'type': 'status_code', 'expected': 200},
                    {'name': '项目ID一致', 'type': 'json_path', 'json_path': '$.id', 'expected': '{{projectId}}'},
                    {'name': '项目名称一致', 'type': 'json_path', 'json_path': '$.name', 'expected': '{{projectName}}'},
                ],
                'order': 4,
            },
            {
                'name': '5-修改项目',
                'method': 'PATCH',
                'url': '{{base_url}}/api/projects/{{projectId}}/',
                'headers': AUTH_HEADERS,
                'body': {
                    'type': 'json',
                    'data': {
                        'description': 'P0链路已更新',
                        'status': 'active',
                    },
                },
                'variable_extractors': [],
                'assertions': [
                    {'name': '修改成功', 'type': 'status_code', 'expected': 200},
                    {'name': '描述已更新', 'type': 'json_path', 'json_path': '$.description', 'expected': 'P0链路已更新'},
                ],
                'order': 5,
            },
            {
                'name': '6-删除项目',
                'method': 'DELETE',
                'url': '{{base_url}}/api/projects/{{projectId}}/',
                'headers': AUTH_HEADERS,
                'body': {'type': 'none', 'data': {}},
                'variable_extractors': [],
                'assertions': [
                    {'name': '删除成功', 'type': 'status_code', 'expected': 204},
                ],
                'order': 6,
            },
        ]

        created_requests = []
        for item in request_defs:
            api_request, _ = ApiRequest.objects.update_or_create(
                collection=collection,
                name=item['name'],
                defaults={
                    'description': 'P0变量链路示例',
                    'method': item['method'],
                    'url': item['url'],
                    'headers': item['headers'],
                    'params': item.get('params', {}),
                    'body': item['body'],
                    'auth': {},
                    'pre_request_script': '',
                    'post_request_script': '',
                    'variable_extractors': item['variable_extractors'],
                    'assertions': item['assertions'],
                    'order': item['order'],
                    'created_by': user,
                },
            )
            created_requests.append(api_request)

        suite, _ = TestSuite.objects.update_or_create(
            project=project,
            name=suite_name,
            defaults={
                'description': '验证 accessToken / projectId 在步骤间自动传递',
                'environment': environment,
                'created_by': user,
            },
        )
        suite.environment = environment
        suite.save(update_fields=['environment', 'updated_at'])

        TestSuiteRequest.objects.filter(test_suite=suite).delete()
        for index, api_request in enumerate(created_requests):
            TestSuiteRequest.objects.create(
                test_suite=suite,
                request=api_request,
                order=index + 1,
                enabled=True,
                assertions=[],
            )

        self.stdout.write(self.style.SUCCESS('P0 示例数据已就绪'))
        self.stdout.write(f'接口测试项目: {project.name} (ID: {project.id})')
        self.stdout.write(f'测试套件: {suite.name} (ID: {suite.id})')
        self.stdout.write(f'环境: {environment.name}')
        self.stdout.write(f'基础地址: {base_url}')
        self.stdout.write(f'登录账号: {username}')
        self.stdout.write('')
        self.stdout.write('验证步骤:')
        self.stdout.write('1. 打开 接口测试 -> 自动化测试')
        self.stdout.write(f'2. 选择项目「{project.name}」')
        self.stdout.write(f'3. 运行套件「{suite.name}」')
        self.stdout.write('4. 确认 6 个步骤全部通过，且后续步骤使用了前面提取的变量')
