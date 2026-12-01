from django.db import transaction
from django.utils import timezone
from apps.audit_logs.utils import write_audit_log
from apps.installation_events.models import InstallationEvent
from .models import DeviceAssignment


def is_managed_device(assignment) -> bool:
    """Phase 7: ask the configured MDM provider; BYOD is work-scope only.

    The mock provider reports company-owned assignments as managed. A stubbed
    AMAPI provider is unavailable by design until a real vendor is chosen.
    """
    from apps.mdm.providers import ProviderUnavailable, get_provider

    if assignment.ownership_type == DeviceAssignment.OwnershipType.BYOD:
        return False
    try:
        provider = get_provider()
        installation = assignment.installations.order_by('-created_at').first()
        if not installation:
            return False
        return bool(provider.get_device_state(installation).get('managed'))
    except ProviderUnavailable:
        return False


ALLOWED = {
    DeviceAssignment.Status.ASSIGNED: {DeviceAssignment.Status.INVITATION_CREATED, DeviceAssignment.Status.REVOKED},
    DeviceAssignment.Status.PENDING: {DeviceAssignment.Status.INVITATION_CREATED, DeviceAssignment.Status.ENROLLMENT_PENDING, DeviceAssignment.Status.REVOKED},
    DeviceAssignment.Status.INVITATION_CREATED: {DeviceAssignment.Status.DOWNLOAD_AUTHORIZED, DeviceAssignment.Status.ENROLLMENT_PENDING, DeviceAssignment.Status.REVOKED, DeviceAssignment.Status.SUSPENDED},
    DeviceAssignment.Status.DOWNLOAD_AUTHORIZED: {DeviceAssignment.Status.DOWNLOADED, DeviceAssignment.Status.INSTALLED_PENDING_LAUNCH, DeviceAssignment.Status.ENROLLMENT_PENDING, DeviceAssignment.Status.REVOKED},
    DeviceAssignment.Status.DOWNLOADED: {DeviceAssignment.Status.INSTALLED_PENDING_LAUNCH, DeviceAssignment.Status.ENROLLMENT_PENDING, DeviceAssignment.Status.REVOKED},
    DeviceAssignment.Status.INSTALLED_PENDING_LAUNCH: {DeviceAssignment.Status.ENROLLMENT_PENDING, DeviceAssignment.Status.VERIFICATION_FAILED, DeviceAssignment.Status.REVOKED},
    DeviceAssignment.Status.ENROLLMENT_PENDING: {DeviceAssignment.Status.VERIFIED, DeviceAssignment.Status.VERIFICATION_FAILED, DeviceAssignment.Status.ADMIN_APPROVAL_PENDING, DeviceAssignment.Status.ACTIVE, DeviceAssignment.Status.REVOKED},
    DeviceAssignment.Status.VERIFIED: {DeviceAssignment.Status.ADMIN_APPROVAL_PENDING, DeviceAssignment.Status.ACTIVE, DeviceAssignment.Status.REVOKED, DeviceAssignment.Status.SUSPENDED},
    DeviceAssignment.Status.ADMIN_APPROVAL_PENDING: {DeviceAssignment.Status.ACTIVE, DeviceAssignment.Status.VERIFICATION_FAILED, DeviceAssignment.Status.REVOKED},
    DeviceAssignment.Status.ACTIVE: {DeviceAssignment.Status.SUSPENDED, DeviceAssignment.Status.REVOKED, DeviceAssignment.Status.ENROLLMENT_PENDING},
    DeviceAssignment.Status.VERIFICATION_FAILED: {DeviceAssignment.Status.ENROLLMENT_PENDING, DeviceAssignment.Status.REVOKED},
    DeviceAssignment.Status.SUSPENDED: {DeviceAssignment.Status.ACTIVE, DeviceAssignment.Status.REVOKED},
    DeviceAssignment.Status.REVOKED: set(),
}


def transition_assignment(assignment, to_status, *, actor=None, event_type=None, metadata=None, ip=None):
    with transaction.atomic():
        a = DeviceAssignment.objects.select_for_update().get(pk=assignment.pk)
        if a.status == to_status:
            return a
        allowed = ALLOWED.get(a.status, set())
        if to_status not in allowed:
            # allow common enrollment flow hops
            if to_status == DeviceAssignment.Status.ENROLLMENT_PENDING and a.status in {DeviceAssignment.Status.ASSIGNED,DeviceAssignment.Status.PENDING,DeviceAssignment.Status.INVITATION_CREATED,DeviceAssignment.Status.DOWNLOAD_AUTHORIZED,DeviceAssignment.Status.DOWNLOADED,DeviceAssignment.Status.INSTALLED_PENDING_LAUNCH,DeviceAssignment.Status.VERIFICATION_FAILED,DeviceAssignment.Status.ACTIVE}:
                pass
            elif to_status == DeviceAssignment.Status.ADMIN_APPROVAL_PENDING and a.status in {DeviceAssignment.Status.ENROLLMENT_PENDING,DeviceAssignment.Status.VERIFIED}:
                pass
            elif to_status == DeviceAssignment.Status.ACTIVE and a.status in {DeviceAssignment.Status.ENROLLMENT_PENDING,DeviceAssignment.Status.VERIFIED,DeviceAssignment.Status.ADMIN_APPROVAL_PENDING}:
                pass
            elif to_status == DeviceAssignment.Status.VERIFICATION_FAILED and a.status in {DeviceAssignment.Status.ENROLLMENT_PENDING,DeviceAssignment.Status.INSTALLED_PENDING_LAUNCH,DeviceAssignment.Status.ADMIN_APPROVAL_PENDING}:
                pass
            else:
                raise ValueError(f"Invalid transition {a.status} -> {to_status}")
        from_status = a.status
        a.status = to_status
        update_fields = ['status', 'updated_at']
        a.save(update_fields=update_fields)
        if event_type:
            InstallationEvent.objects.create(assignment=a, event_type=event_type, metadata=metadata or {})
        write_audit_log(actor=actor, action=f'ASSIGNMENT_STATUS_{to_status}', object_type='DeviceAssignment', object_id=a.id, metadata={'from': from_status, 'to': to_status, **(metadata or {})}, ip=ip)
        return a
