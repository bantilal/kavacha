from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import SecurityAlertViewSet, recent_alerts

router = DefaultRouter()
router.register(r'security/alerts', SecurityAlertViewSet, basename='security-alert')
urlpatterns = [
    path('security/recent-alerts/', recent_alerts, name='recent-alerts'),
    *router.urls,
]
