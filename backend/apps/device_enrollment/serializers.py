from rest_framework import serializers
from .models import EnrollmentInvitation


class EnrollmentInvitationSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='assignment.employee.full_name', read_only=True)
    employee_code = serializers.CharField(source='assignment.employee.employee_code', read_only=True)
    assignment_label = serializers.CharField(source='assignment.device_label', read_only=True)
    status = serializers.CharField(read_only=True)

    class Meta:
        model = EnrollmentInvitation
        fields = ['id','assignment','employee_name','employee_code','assignment_label','token_tail','expires_at','redeemed_at','revoked_at','download_count','link_opened_at','status','created_at']
        read_only_fields = ['id','token_tail','redeemed_at','revoked_at','download_count','link_opened_at','status','created_at']


class EnrollmentInvitationCreateSerializer(serializers.Serializer):
    assignment = serializers.UUIDField()
    expires_in_hours = serializers.ChoiceField(choices=[24,72,168], default=72)
