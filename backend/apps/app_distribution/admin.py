from django.contrib import admin
from .models import AppDistribution
@admin.register(AppDistribution)
class AppDistributionAdmin(admin.ModelAdmin):
    list_display = ('assignment','release','status','authorized_count','download_count')
