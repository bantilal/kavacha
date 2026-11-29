from django.urls import path
from .dashboard import DashboardSummaryView

urlpatterns = [
    path('dashboard/summary/', DashboardSummaryView.as_view(), name='dashboard-summary'),
]
