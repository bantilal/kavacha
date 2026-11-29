from django.contrib import admin
from .models import AppRelease
@admin.register(AppRelease)
class AppReleaseAdmin(admin.ModelAdmin):
    list_display = ('version_name','version_code','package_name','channel','status','is_mandatory','created_at')
    list_filter = ('channel','status','platform')
    search_fields = ('version_name','package_name','sha256')
