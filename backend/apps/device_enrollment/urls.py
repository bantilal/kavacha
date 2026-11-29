from rest_framework.routers import DefaultRouter
from .views import EnrollmentInvitationViewSet

router = DefaultRouter()
router.register(r'enrollment-invitations', EnrollmentInvitationViewSet, basename='enrollment-invitation')
urlpatterns = router.urls
