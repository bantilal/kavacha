import uuid

from django.conf import settings

from .base import MdmProvider, ProviderUnavailable


class MockMdmProvider(MdmProvider):
    """Local development provider. Records commands in memory; performs no device action."""

    name = 'mock'

    def __init__(self):
        self._commands = {}

    def describe(self):
        return {
            'name': self.name,
            'label': 'MOCK provider',
            'real_actions': False,
            'note': 'In-memory only. No lock, wipe or reset is sent to any real device.',
        }

    def get_device_state(self, installation):
        company = installation.assignment.ownership_type == 'COMPANY'
        return {
            'managed': company,
            'compliance': 'MOCK_COMPLIANT' if company else 'BYOD_WORK_SCOPE_ONLY',
            'note': 'MOCK state; no MDM enrollment was performed.',
        }

    def issue_command(self, *, installation, action, reason, requested_by):
        if getattr(settings, 'MDM_MOCK_FAIL_COMMANDS', False):
            raise ProviderUnavailable('MOCK provider simulated a command failure; no device action was attempted.')
        command_id = f'mock-{uuid.uuid4().hex[:12]}'
        self._commands[command_id] = {
            'installation_id': str(installation.id), 'action': action,
            'reason': reason, 'requested_by': str(getattr(requested_by, 'id', '') or ''),
        }
        return {
            'provider_command_id': command_id,
            'status': 'ACCEPTED',
            'detail': f'MOCK provider accepted {action}; no real device action was performed.',
        }
