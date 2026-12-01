from django.urls import path

from .views import PilotReadinessView, PilotRolesView, ReEnrolView

urlpatterns = [
    path('readiness/', PilotReadinessView.as_view(), name='pilot-readiness'),
    path('roles/', PilotRolesView.as_view(), name='pilot-roles'),
    path('assignments/<uuid:pk>/reenrol/', ReEnrolView.as_view(), name='pilot-reenrol'),
]
