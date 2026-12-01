"""Android Management API provider stub.

This is deliberately not wired to any Google Cloud project. Real AMAPI needs:
enterprise/project choice, service-account credentials, an enterprise name and a
policy. Those values must be supplied by the owner before this class can be
implemented; no placeholder credential is stored in the repository.
"""
from .base import MdmProvider, ProviderUnavailable

VENDOR_CHOICE_REQUIRED = (
    'AMAPI provider is not configured. Choose the Google Cloud project/enterprise '
    'and supply credentials outside the repository before enabling real MDM.'
)


class AmapiStubProvider(MdmProvider):
    name = 'amapi-stub'

    def describe(self):
        return {
            'name': self.name,
            'label': 'MOCK provider (AMAPI stub)',
            'real_actions': False,
            'note': VENDOR_CHOICE_REQUIRED,
        }

    def get_device_state(self, installation):
        raise ProviderUnavailable(VENDOR_CHOICE_REQUIRED)

    def issue_command(self, *, installation, action, reason, requested_by):
        raise ProviderUnavailable(VENDOR_CHOICE_REQUIRED)
