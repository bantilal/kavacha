from django.urls import path
from .views import DistributionStatusView
urlpatterns = [path('distribution/', DistributionStatusView.as_view(), name='distribution-status')]
