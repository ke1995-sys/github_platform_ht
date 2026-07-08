from rest_framework import serializers

from .crypto_utils import encrypt_secret
from .data_source_service import fetch_data_rows
from .db_executor import test_connection
from .models import DatabaseConnection, ParameterDataSource


class DatabaseConnectionSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = DatabaseConnection
        fields = [
            'id', 'name', 'description', 'db_type', 'host', 'port', 'database',
            'username', 'password', 'is_active', 'created_by', 'created_by_name',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['created_by', 'created_at', 'updated_at']

    def create(self, validated_data):
        password = validated_data.pop('password', '')
        validated_data['password_encrypted'] = encrypt_secret(password)
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        if password is not None and password != '':
            instance.password_encrypted = encrypt_secret(password)
        return super().update(instance, validated_data)


class ParameterDataSourceSerializer(serializers.ModelSerializer):
    connection_name = serializers.CharField(source='connection.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    preview_rows = serializers.SerializerMethodField()

    class Meta:
        model = ParameterDataSource
        fields = [
            'id', 'name', 'description', 'source_type',
            'inline_content', 'csv_content', 'csv_has_header',
            'connection', 'connection_name', 'query_sql', 'column_mapping',
            'max_rows', 'is_active', 'created_by', 'created_by_name',
            'preview_rows', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_by', 'created_at', 'updated_at', 'preview_rows']

    def get_preview_rows(self, obj):
        try:
            rows = fetch_data_rows(obj)
            return rows[:5]
        except Exception as exc:
            return {'error': str(exc)}

    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)


class PreviewDataSourceSerializer(serializers.Serializer):
    rows = serializers.ListField(child=serializers.DictField(), read_only=True)
    total = serializers.IntegerField(read_only=True)
    error = serializers.CharField(read_only=True, required=False)


class TestConnectionSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
