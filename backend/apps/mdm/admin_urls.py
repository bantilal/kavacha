from django.urls import path

from .views import AdminMdmCommandListView, AdminMdmCommandView, AdminMdmDeviceListView

urlpatterns = [
    path('mdm/devices/', AdminMdmDeviceListView.as_view(), name='admin-mdm-devices'),
    path('mdm/devices/<uuid:installation_id>/commands/', AdminMdmCommandView.as_view(), name='admin-mdm-command'),
    path('mdm/commands/', AdminMdmCommandListView.as_view(), name='admin-mdm-commands'),
]
