import logging

from django.db import models
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import RecordingSession, UiProject
from .recording_service import (
    build_preview_from_events,
    confirm_recording_import,
    start_recording_session,
    stop_recording_session,
)
from .serializers import RecordingSessionSerializer

logger = logging.getLogger(__name__)


class RecordingSessionViewSet(viewsets.ModelViewSet):
    """UI 页面录制会话"""
    serializer_class = RecordingSessionSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['project', 'status']
    ordering = ['-created_at']
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        user = self.request.user
        accessible = UiProject.objects.filter(
            models.Q(owner=user) | models.Q(members=user)
        ).distinct()
        return RecordingSession.objects.filter(project__in=accessible).select_related('project', 'created_by')

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, status='draft')

    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        session = self.get_object()
        try:
            start_recording_session(session)
            session.refresh_from_db()
            return Response(self.get_serializer(session).data)
        except Exception as exc:
            logger.exception('启动录制失败')
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def stop(self, request, pk=None):
        session = self.get_object()
        try:
            stop_recording_session(session)
            session.refresh_from_db()
            return Response(self.get_serializer(session).data)
        except Exception as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def build_preview(self, request, pk=None):
        session = self.get_object()
        page_name = request.data.get('page_name', session.page_name)
        preview = build_preview_from_events(session.events, page_name)
        session.preview_data = preview
        if page_name:
            session.page_name = page_name
            session.save(update_fields=['preview_data', 'page_name', 'updated_at'])
        else:
            session.save(update_fields=['preview_data', 'updated_at'])
        return Response({'preview_data': preview, 'session': self.get_serializer(session).data})

    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        session = self.get_object()
        test_case_name = (request.data.get('test_case_name') or '').strip()
        if not test_case_name:
            return Response({'error': '请填写用例名称'}, status=status.HTTP_400_BAD_REQUEST)

        preview_data = request.data.get('preview_data') or session.preview_data
        try:
            test_case, created_elements, summary = confirm_recording_import(
                session,
                user=request.user,
                test_case_name=test_case_name,
                test_case_description=request.data.get('test_case_description', ''),
                preview_data=preview_data,
            )
            session.refresh_from_db()
            return Response({
                'message': '导入成功',
                'test_case_id': test_case.id,
                'test_case_name': test_case.name,
                'created_element_count': len(created_elements),
                'summary': summary,
                'session': self.get_serializer(session).data,
            })
        except Exception as exc:
            logger.exception('录制导入失败')
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        session = self.get_object()
        if session.status == 'recording':
            try:
                stop_recording_session(session)
            except Exception:
                pass
        session.status = 'cancelled'
        session.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(session).data)
