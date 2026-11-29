from django.contrib import admin
from .models import EnrollmentInvitation
@admin.register(EnrollmentInvitation)
class EnrollmentInvitationAdmin(admin.ModelAdmin):
    list_display = ('assignment','token_tail','expires_at','redeemed_at','revoked_at','download_count','created_at')
    search_fields = ('token_tail','assignment__employee__full_name')
