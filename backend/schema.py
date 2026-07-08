"""
OpenAPI / Swagger 文档增强：自动为接口与字段补充中文说明。
"""
from __future__ import annotations

import inspect
import re
from typing import Any, Dict, List, Optional

from django.db import models
from drf_spectacular.openapi import AutoSchema
from drf_spectacular.plumbing import get_doc
from rest_framework import serializers

# HTTP 动作 → 中文摘要前缀
ACTION_SUMMARY_PREFIX = {
    'list': '获取列表',
    'retrieve': '获取详情',
    'create': '创建',
    'update': '完整更新',
    'partial_update': '部分更新',
    'destroy': '删除',
}

# URL 路径首段 → 中文模块标签
PATH_TAG_TRANSLATIONS = {
    'auth': '用户认证',
    'users': '用户管理',
    'projects': '项目管理',
    'testcases': '测试用例',
    'testsuites': '测试套件',
    'executions': '测试执行',
    'reports': '测试报告',
    'reviews': '用例评审',
    'versions': '版本管理',
    'assistant': 'AI 助手',
    'requirement-analysis': '需求分析',
    'ui-automation': 'UI 自动化',
    'app-automation': 'APP 自动化',
    'api-testing': 'API 测试',
    'core': '系统核心',
    'data-factory': '数据工厂',
    'analytics': '数据分析',
}

# 常见字段名 → 中文说明（用于非 Model 字段或显式声明字段）
COMMON_FIELD_DESCRIPTIONS = {
    'id': '主键 ID',
    'pk': '主键 ID',
    'name': '名称',
    'title': '标题',
    'description': '描述',
    'status': '状态',
    'type': '类型',
    'content': '内容',
    'code': '编码',
    'email': '邮箱地址',
    'username': '用户名',
    'password': '密码',
    'password_confirm': '确认密码（需与 password 一致）',
    'phone': '手机号',
    'avatar': '头像 URL 或文件',
    'token': '访问令牌',
    'refresh': 'JWT 刷新令牌',
    'access': 'JWT 访问令牌',
    'message': '提示信息',
    'detail': '错误详情',
    'results': '分页结果列表',
    'count': '总记录数',
    'next': '下一页链接',
    'previous': '上一页链接',
    'created_at': '创建时间',
    'updated_at': '更新时间',
    'created_by': '创建人 ID',
    'updated_by': '更新人 ID',
    'owner': '负责人 ID',
    'project': '关联项目 ID',
    'project_id': '关联项目 ID',
    'task': '关联任务 ID',
    'task_id': '关联任务 ID',
    'user': '关联用户 ID',
    'user_id': '关联用户 ID',
    'member_ids': '成员用户 ID 列表',
    'is_active': '是否启用',
    'is_enabled': '是否启用',
    'is_default': '是否为默认配置',
    'notify_on_success': '任务执行成功时是否发送通知',
    'notify_on_failure': '任务执行失败时是否发送通知',
    'notify_on_timeout': '任务执行超时时是否发送通知',
    'notify_on_error': '任务执行出错时是否发送通知',
    'notification_type': '通知类型（email=邮箱 / webhook=Webhook / both=两者）',
    'notification_type_input': '通知类型输入（email / webhook / both）',
    'notification_type_display': '通知类型的中文显示名',
    'notification_config_info': '关联通知配置的摘要信息',
    'active_types': '当前激活的通知渠道（邮箱、Webhook 等）',
    'requirement_text': '需求描述文本',
    'use_writer_model': '是否使用编写模型生成用例',
    'use_reviewer_model': '是否使用评审模型审核用例',
    'captcha_key': '图形验证码 key',
    'captcha_code': '图形验证码内容',
    'verify_code': '短信/邮箱验证码',
    'swagger_url': 'Swagger/OpenAPI 文档 URL',
    'swagger_content': 'Swagger/OpenAPI 文档 JSON 内容',
    'base_url': '接口基础 URL',
    'use_ai': '是否启用 AI 生成',
}

# 字段名后缀 → 说明模板
FIELD_SUFFIX_PATTERNS = (
    ('_display', '的中文显示名称（只读）'),
    ('_name', '的名称（只读）'),
    ('_info', '的摘要信息（只读）'),
    ('_count', '的数量（只读）'),
    ('_ids', ' ID 列表'),
    ('_id', ' ID'),
)


def _first_line(text: str) -> str:
    if not text:
        return ''
    return text.strip().split('\n')[0].strip()


def _format_choices(model_field) -> str:
    choices = getattr(model_field, 'choices', None)
    if not choices:
        return ''
    parts = []
    for value, label in choices:
        parts.append(f'{value}（{label}）')
    return '可选值：' + '、'.join(parts)


def _infer_from_field_name(field_name: str, source: str = '') -> Optional[str]:
    if field_name in COMMON_FIELD_DESCRIPTIONS:
        return COMMON_FIELD_DESCRIPTIONS[field_name]

    for suffix, template in FIELD_SUFFIX_PATTERNS:
        if field_name.endswith(suffix) and len(field_name) > len(suffix):
            prefix = field_name[: -len(suffix)]
            if prefix.endswith('_'):
                prefix = prefix[:-1]
            readable = re.sub(r'_+', ' ', prefix).strip()
            if suffix == '_name' and source and '.' in source:
                return f'关联字段 {source} 的名称（只读）'
            return f'{readable}{template}'

    if field_name.endswith('_at'):
        readable = field_name.replace('_', ' ')
        return f'{readable}（时间戳）'

    return None


def _get_model_from_serializer(serializer) -> Optional[type]:
    meta = getattr(serializer, 'Meta', None)
    if meta and getattr(meta, 'model', None):
        return meta.model
    parent = getattr(serializer, 'parent', None)
    if parent is not None:
        return _get_model_from_serializer(parent)
    return None


def _resolve_model_field(model, field_name: str, source: str):
    lookup = source or field_name
    if not model or not lookup or '.' in lookup:
        return None
    try:
        return model._meta.get_field(lookup)
    except Exception:
        return None


def _build_model_field_description(model_field) -> str:
    parts: List[str] = []
    help_text = getattr(model_field, 'help_text', None)
    verbose_name = getattr(model_field, 'verbose_name', None)
    if help_text:
        parts.append(str(help_text))
    elif verbose_name:
        parts.append(str(verbose_name))

    if getattr(model_field, 'choices', None):
        choices_text = _format_choices(model_field)
        if choices_text:
            parts.append(choices_text)

    is_pk = getattr(model_field, 'primary_key', False)
    if not is_pk and (getattr(model_field, 'null', False) or getattr(model_field, 'blank', False)):
        parts.append('可为空')

    if getattr(model_field, 'unique', False) and not is_pk:
        parts.append('唯一')

    return '；'.join(parts)


def _resolve_method_field_description(field) -> Optional[str]:
    if not isinstance(field, serializers.SerializerMethodField):
        return None
    parent = getattr(field, 'parent', None)
    if parent is None:
        return None
    method = getattr(parent, f'get_{field.field_name}', None)
    if method and method.__doc__:
        return _first_line(inspect.cleandoc(method.__doc__))
    return _infer_from_field_name(field.field_name)


def _resolve_serializer_field_description(field) -> Optional[str]:
    if field.help_text:
        return str(field.help_text)

    method_desc = _resolve_method_field_description(field)
    if method_desc:
        return method_desc

    model = _get_model_from_serializer(field.parent)
    model_field = _resolve_model_field(model, field.field_name, getattr(field, 'source', '') or field.field_name)
    if model_field is not None:
        desc = _build_model_field_description(model_field)
        if desc:
            return desc

    source = getattr(field, 'source', '') or field.field_name
    return _infer_from_field_name(field.field_name, source)


def _get_resource_name(view, serializer) -> str:
    view_doc = _first_line(get_doc(view.__class__))
    if view_doc:
        return view_doc.replace('视图集', '').replace('（只读）', '').strip()

    if serializer is not None:
        serializer_doc = _first_line(get_doc(serializer.__class__))
        if serializer_doc:
            return serializer_doc.replace('序列化器', '').strip()
        model = _get_model_from_serializer(serializer)
        if model is not None:
            return str(model._meta.verbose_name)

    class_name = view.__class__.__name__
    if class_name.endswith('ViewSet'):
        class_name = class_name[:-7]
    return re.sub(r'(?<!^)(?=[A-Z])', ' ', class_name).strip()


class DocumentedAutoSchema(AutoSchema):
    """自动补充中文字段说明、接口摘要与模块标签。"""

    def get_summary(self) -> Optional[str]:
        summary = super().get_summary()
        if summary:
            return summary

        action = getattr(self.view, 'action', None) or self.method.lower()
        action_method = getattr(self.view, action, None)
        action_doc = _first_line(get_doc(action_method)) if action_method else ''
        if action_doc and action not in ACTION_SUMMARY_PREFIX:
            return action_doc

        serializer = self._get_serializer()
        resource = _get_resource_name(self.view, serializer)
        prefix = ACTION_SUMMARY_PREFIX.get(action)
        if prefix and resource:
            return f'{prefix} - {resource}'
        if action_doc:
            return action_doc
        if resource:
            return resource

        description = self.get_description()
        if description:
            return _first_line(description)
        return None

    def get_tags(self) -> List[str]:
        tags = super().get_tags()
        if not tags:
            return tags
        translated = []
        for tag in tags:
            translated.append(PATH_TAG_TRANSLATIONS.get(tag, tag))
        return translated

    def _get_serializer_field_meta(self, field, direction):
        meta = super()._get_serializer_field_meta(field, direction)
        if not meta.get('description'):
            description = _resolve_serializer_field_description(field)
            if description:
                meta['description'] = description
        return meta


def postprocess_schema_enrich_tags(result: Dict[str, Any], **kwargs) -> Dict[str, Any]:
    """后处理：统一中文标签描述，并为缺少 description 的组件字段补全说明。"""
    tag_descriptions = {
        '用户认证': '登录、注册、验证码等认证相关接口',
        '用户管理': '用户信息、个人资料管理',
        '项目管理': '测试项目及成员管理',
        '测试用例': '手工测试用例 CRUD 与附件',
        '测试套件': '测试套件组织与管理',
        '测试执行': '测试计划与执行记录',
        '测试报告': '测试报告生成与查看',
        '用例评审': '测试用例评审流程',
        '版本管理': '版本/发布管理',
        'AI 助手': 'Dify AI 对话助手',
        '需求分析': 'AI 需求文档解析与用例生成',
        'UI 自动化': 'Web UI 自动化测试（Selenium/Playwright）',
        'APP 自动化': '移动端 APP 自动化测试',
        'API 测试': 'HTTP/WebSocket 接口测试与定时任务',
        '系统核心': '通知配置等系统级功能',
        '数据工厂': '测试数据生成工具',
        '数据分析': '埋点与统计分析',
    }

    if 'tags' not in result:
        result['tags'] = []

    existing = {t.get('name') for t in result.get('tags', []) if isinstance(t, dict)}
    for name, desc in tag_descriptions.items():
        if name in existing:
            for tag in result['tags']:
                if tag.get('name') == name and not tag.get('description'):
                    tag['description'] = desc
        else:
            result['tags'].append({'name': name, 'description': desc})

    return result
