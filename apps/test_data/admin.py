from django.contrib import admin

from .models import DatabaseConnection, ParameterDataSource


@admin.register(DatabaseConnection)
class DatabaseConnectionAdmin(admin.ModelAdmin):
    list_display = ['name', 'db_type', 'host', 'database', 'is_active', 'created_by', 'updated_at']
    search_fields = ['name', 'host', 'database']


@admin.register(ParameterDataSource)
class ParameterDataSourceAdmin(admin.ModelAdmin):
    list_display = ['name', 'source_type', 'connection', 'max_rows', 'is_active', 'created_by', 'updated_at']
    search_fields = ['name']
    list_filter = ['source_type', 'is_active']
