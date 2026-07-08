from django.contrib.auth import get_user_model
from django.db import models

User = get_user_model()


class DatabaseConnection(models.Model):
    DB_TYPE_CHOICES = [
        ('mysql', 'MySQL'),
    ]

    name = models.CharField(max_length=200, verbose_name='连接名称')
    description = models.TextField(blank=True, default='', verbose_name='描述')
    db_type = models.CharField(max_length=20, choices=DB_TYPE_CHOICES, default='mysql', verbose_name='数据库类型')
    host = models.CharField(max_length=255, verbose_name='主机')
    port = models.PositiveIntegerField(default=3306, verbose_name='端口')
    database = models.CharField(max_length=200, verbose_name='数据库名')
    username = models.CharField(max_length=200, verbose_name='用户名')
    password_encrypted = models.TextField(verbose_name='加密密码')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='db_connections', verbose_name='创建者')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'test_data_db_connections'
        verbose_name = '数据库连接'
        verbose_name_plural = '数据库连接'
        ordering = ['-updated_at']

    def __str__(self):
        return self.name


class ParameterDataSource(models.Model):
    SOURCE_INLINE_JSON = 'inline_json'
    SOURCE_CSV = 'csv'
    SOURCE_SQL = 'sql'

    SOURCE_TYPE_CHOICES = [
        (SOURCE_INLINE_JSON, '内联 JSON'),
        (SOURCE_CSV, 'CSV'),
        (SOURCE_SQL, 'SQL 查询'),
    ]

    name = models.CharField(max_length=200, verbose_name='数据源名称')
    description = models.TextField(blank=True, default='', verbose_name='描述')
    source_type = models.CharField(max_length=20, choices=SOURCE_TYPE_CHOICES, default=SOURCE_INLINE_JSON, verbose_name='来源类型')
    inline_content = models.TextField(blank=True, default='', verbose_name='内联 JSON 内容')
    csv_content = models.TextField(blank=True, default='', verbose_name='CSV 内容')
    csv_has_header = models.BooleanField(default=True, verbose_name='CSV 含表头')
    connection = models.ForeignKey(
        DatabaseConnection,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='data_sources',
        verbose_name='数据库连接',
    )
    query_sql = models.TextField(blank=True, default='', verbose_name='SQL 查询')
    column_mapping = models.JSONField(default=dict, blank=True, verbose_name='列映射')
    max_rows = models.PositiveIntegerField(default=100, verbose_name='最大行数')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='parameter_data_sources', verbose_name='创建者')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'test_data_parameter_sources'
        verbose_name = '参数数据源'
        verbose_name_plural = '参数数据源'
        ordering = ['-updated_at']

    def __str__(self):
        return self.name
