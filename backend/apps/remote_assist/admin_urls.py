from django.urls import path

from .views import AdminAssistEventsView, AdminAssistSessionView, AdminAssistStopView

urlpatterns = [
    path('remote-assist/sessions/', AdminAssistSessionView.as_view(), name='admin-assist-sessions'),
    path('remote-assist/sessions/<uuid:pk>/stop/', AdminAssistStopView.as_view(), name='admin-assist-stop'),
    path('remote-assist/sessions/<uuid:pk>/events/', AdminAssistEventsView.as_view(), name='admin-assist-events'),
]
