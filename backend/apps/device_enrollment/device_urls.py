from django.urls import path
from .enrollment_views import device_status
urlpatterns = [path('status/', device_status, name='device-status')]
