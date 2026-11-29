import json
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.device_enrollment.models import EnrollmentInvitation
from apps.device_enrollment.services import hash_token
from apps.device_enrollment.views import EnrollmentInvitationViewSet
from apps.devices.models import DeviceAssignment
from apps.employees.models import Employee


@pytest.fixture
def admin_user(db):
    return get_user_model().objects.create_user(username='regenadmin', password='Pass12345!', role='ORG_ADMIN')


@pytest.fixture
def assignment(db):
    emp = Employee.objects.create(employee_code='EMP-REGEN', full_name='Regen User', email='regen@example.com', status=Employee.Status.INVITED)
    return DeviceAssignment.objects.create(employee=emp, device_label='Regen Device', ownership_type=DeviceAssignment.OwnershipType.BYOD, status=DeviceAssignment.Status.PENDING, requires_admin_approval=True)


def _regen(admin_user, inv):
    req = APIRequestFactory().post(f'/api/v1/admin/enrollment-invitations/{inv.id}/regenerate/', {}, format='json')
    force_authenticate(req, user=admin_user)
    resp = EnrollmentInvitationViewSet.as_view({'post': 'regenerate'})(req, pk=str(inv.id))
    resp.render()
    return resp


def _create(admin_user, asg):
    req = APIRequestFactory().post('/api/v1/admin/enrollment-invitations/', {'assignment': str(asg.id), 'expires_in_hours': 72}, format='json')
    force_authenticate(req, user=admin_user)
    return EnrollmentInvitationViewSet.as_view({'post': 'create'})(req)


@pytest.mark.django_db
@pytest.mark.parametrize('field', ['redeemed_at', 'revoked_at'])
def test_regenerate_used_or_revoked_invitation_exact_body(admin_user, assignment, field):
    inv = EnrollmentInvitation.objects.create(assignment=assignment, token_hash=hash_token(f'tok-{field}'), token_tail='tail', expires_at=timezone.now() + timedelta(hours=1), **{field: timezone.now()})
    resp = _regen(admin_user, inv)
    assert resp.status_code == 400
    assert resp.content.decode() == '{"detail":"Cannot regenerate a used/revoked invitation."}'
    assert len(resp.content) == 57


@pytest.mark.django_db
def test_regenerate_expired_invitation_is_allowed(admin_user, assignment):
    inv = EnrollmentInvitation.objects.create(assignment=assignment, token_hash=hash_token('tok-expired'), token_tail='tail', expires_at=timezone.now() - timedelta(hours=1))
    resp = _regen(admin_user, inv)
    assert resp.status_code == 200
    inv.refresh_from_db()
    assert inv.expires_at > timezone.now()


@pytest.mark.django_db
@pytest.mark.parametrize('assignment_status,expected', [
    (DeviceAssignment.Status.ACTIVE, 201),
    (DeviceAssignment.Status.PENDING, 201),
    (DeviceAssignment.Status.REVOKED, 400),
])
def test_create_invitation_by_assignment_status(admin_user, assignment, assignment_status, expected):
    assignment.status = assignment_status
    assignment.save(update_fields=['status'])
    resp = _create(admin_user, assignment)
    assert resp.status_code == expected
