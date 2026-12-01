# Phase 7 API Endpoints — MDM provider boundary

## Provider model

`MdmProvider` (`apps/mdm/providers/base.py`) defines `describe()`, `get_device_state()` and `issue_command()`. The configured provider comes from `MDM_PROVIDER`:

- `mock` (default): `MockMdmProvider`. Records commands in **memory only**, performs no device action, and labels itself `MOCK provider` in every admin response and UI. Safe for development.
- `amapi`: `AmapiStubProvider`. A real provider stub: refuses every state/command call with a clear `AMAPI provider is not configured...` message until a Google Cloud project/enterprise and credentials are chosen. **No AMAPI call is made and no credential is stored in the repository.**
- Unknown values fail closed with `ProviderUnavailable`.

`MDM_MOCK_FAIL_COMMANDS=True` makes the mock fail a command so the failure/audit path can be tested; it never contacts a device.

## Safety rules

- Destructive commands (`LOCK`, `WIPE`, `RESET`) are `SUPER_ADMIN`/`ORG_ADMIN` only (`IsAdminRole`). Read-only staff may view devices; auditors may view command history.
- The admin UI requires a confirmation dialog with a **reason (≥8 chars)** and the typed action name. The API independently requires `confirm: true` and `confirmation_text` equal to the action, plus the same reason validation.
- **BYOD personal devices never receive WIPE, LOCK or RESET**: `available_actions` is empty and the API returns `403`. Company-owned devices only get actions when the assignment is `ACTIVE` and the installation is active + verified.
- Every issued command writes an append-only `MdmCommand`, `MDM_COMMAND_ISSUED` audit entry and installation event in the same transaction. Failed provider calls write `MDM_COMMAND_FAILED` audit/event rows and return `502`; no command record is created.
- `apps.devices.services.is_managed_device()` now asks the provider; BYOD returns `False`. `GET /api/v1/devices/status/` exposes only `device_management` scope text (e.g. `Work-scope only (BYOD)` or `Company-managed (MOCK provider)`).

## `GET /api/v1/admin/mdm/devices/`

```json
{
  "provider": {"name": "mock", "label": "MOCK provider", "real_actions": false, "note": "..."},
  "results": [{
    "installation_id": "...", "assignment_id": "...", "employee": "...", "employee_code": "...",
    "device_label": "...", "ownership_type": "COMPANY|BYOD", "assignment_status": "ACTIVE",
    "installed_version_code": 19, "last_seen_at": "...", "managed": true,
    "compliance": "MOCK_COMPLIANT", "provider_note": "...",
    "available_actions": ["LOCK", "WIPE", "RESET"], "blocked_reason": ""
  }]
}
```

## `POST /api/v1/admin/mdm/devices/<installation_id>/commands/`

```json
{ "action": "WIPE", "reason": "Device reported lost by employee", "confirm": true, "confirmation_text": "WIPE" }
```

Returns `201` with `id`, `action`, `status` (`ACCEPTED`), `provider`, `provider_command_id`, `detail` and `created_at`. Validation failures return `400`; ownership/status restrictions `403`; provider failure `502`.

## `GET /api/v1/admin/mdm/commands/`

Append-only command history with action, status, reason, provider, provider command id, requesting admin, installation and timestamp. Auditors can read this endpoint.

## Admin UI

`/mdm` shows the live provider label, per-device allowed/blocked actions, a typed confirmation dialog for every destructive action, and the append-only command history. `/integrations` shows the explicit MOCK vs REAL table: MDM/AMAPI, FCM, storage, update signing, remote-assist signaling and data requests, including exactly which external accounts/keys are still needed. Both screens have loading, empty, error and read-only states.

## External accounts still needed for REAL MDM

Google Cloud project, AMAPI enterprise name, service-account credentials (path outside repo), an approved device policy, and an owner decision on which enterprise/vendor to use. Until those are supplied, keep `MDM_PROVIDER=mock` and do not treat any command as having reached a device.
