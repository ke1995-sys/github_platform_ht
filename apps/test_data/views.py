from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .data_source_service import fetch_data_rows
from .db_executor import test_connection
from .models import DatabaseConnection, ParameterDataSource
from .serializers import (
    DatabaseConnectionSerializer,
    ParameterDataSourceSerializer,
    PreviewDataSourceSerializer,
    TestConnectionSerializer,
)


class DatabaseConnectionViewSet(viewsets.ModelViewSet):
    queryset = DatabaseConnection.objects.all()
    serializer_class = DatabaseConnectionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return DatabaseConnection.objects.filter(created_by=self.request.user)

    @action(detail=True, methods=['post'])
    def test(self, request, pk=None):
        connection = self.get_object()
        success, message = test_connection(connection)
        serializer = TestConnectionSerializer({'success': success, 'message': message})
        return Response(serializer.data, status=status.HTTP_200_OK if success else status.HTTP_400_BAD_REQUEST)


class ParameterDataSourceViewSet(viewsets.ModelViewSet):
    queryset = ParameterDataSource.objects.all()
    serializer_class = ParameterDataSourceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = ParameterDataSource.objects.filter(created_by=self.request.user).select_related('connection')
        source_type = self.request.query_params.get('source_type')
        if source_type:
            qs = qs.filter(source_type=source_type)
        return qs

    @action(detail=True, methods=['get', 'post'])
    def preview(self, request, pk=None):
        data_source = self.get_object()
        try:
            rows = fetch_data_rows(data_source)
            payload = {'rows': rows[:20], 'total': len(rows)}
        except Exception as exc:
            payload = {'rows': [], 'total': 0, 'error': str(exc)}
        serializer = PreviewDataSourceSerializer(payload)
        return Response(serializer.data)
