from rest_framework.routers import DefaultRouter
from django.urls import path
from .views import AppReleaseViewSet, signed_download_view

router = DefaultRouter()
router.register(r'releases', AppReleaseViewSet, basename='release')
urlpatterns = [path('releases/download/', signed_download_view, name='release-signed-download')] + router.urls
