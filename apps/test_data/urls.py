from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import DatabaseConnectionViewSet, ParameterDataSourceViewSet

router = DefaultRouter()
router.register(r'db-connections', DatabaseConnectionViewSet, basename='db-connection')
router.register(r'parameter-sources', ParameterDataSourceViewSet, basename='parameter-source')

urlpatterns = [
    path('', include(router.urls)),
]
