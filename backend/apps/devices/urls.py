from rest_framework.routers import DefaultRouter
from .views import DeviceAssignmentViewSet

router = DefaultRouter()
router.register(r'device-assignments', DeviceAssignmentViewSet, basename='device-assignment')
urlpatterns = router.urls
