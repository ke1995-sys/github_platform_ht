from rest_framework import serializers


class AnalyticsEventCreateSerializer(serializers.Serializer):
    """埋点事件上报"""
    event_name = serializers.CharField(max_length=100, help_text='事件名称，如 page_view、button_click')
    event_type = serializers.CharField(
        max_length=32, default='custom', required=False,
        help_text='事件类型，默认 custom',
    )
    module = serializers.CharField(
        max_length=64, required=False, allow_blank=True, default='',
        help_text='所属功能模块',
    )
    page_path = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default='',
        help_text='当前页面路径',
    )
    route_name = serializers.CharField(
        max_length=100, required=False, allow_blank=True, default='',
        help_text='路由名称',
    )
    referrer_path = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default='',
        help_text='来源页面路径',
    )
    target_path = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default='',
        help_text='跳转目标路径',
    )
    success = serializers.BooleanField(
        required=False, allow_null=True, default=None,
        help_text='操作是否成功，可为空',
    )
    duration_ms = serializers.IntegerField(
        required=False, allow_null=True, min_value=0, default=None,
        help_text='操作耗时（毫秒）',
    )
    session_id = serializers.CharField(
        max_length=64, required=False, allow_blank=True, default='',
        help_text='会话 ID',
    )
    metadata = serializers.DictField(required=False, default=dict, help_text='扩展元数据')
