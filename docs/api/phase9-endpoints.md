# Phase 9 API Endpoints — hardening and pilot readiness

## Safety model

Phase 9 adds **visibility and a reviewed escape hatch**, not new data collection. Readiness responses contain only booleans, counts, version strings and provider descriptions. They never include `DJANGO_SECRET_KEY`, `DEVICE_JWT_SECRET`, database password, LiveKit secret, FCM credentials, invitation tokens, push tokens or key fingerprints.

`manage.py check --deploy` now runs fail-closed custom checks **only when `DEBUG=False`**. With the default `DEBUG=True` the production checks are skipped and Django's usual local-development warnings remain. The custom checks reject insecure secrets/hosts/CORS, missing DB password, disabled HTTPS transport, unimplemented `amapi`/`livekit`/`fcm` providers and non-HTTPS base URLs. Untested S3 and in-memory Channels produce warnings.

## Admin endpoints

### `GET /api/v1/admin/pilot/readiness/`

Readable by `SUPER_ADMIN`, `ORG_ADMIN`, `SUPPORT_AGENT` and `AUDITOR`; throttled at 10/minute.

```json
{
  "overall": "WARN",
  "mock_pilot_ready": true,
  "real_vendor_ready": false,
  "checks": [{"id": "CAPTURE", "label": "Capture surface", "status": "PASS", "detail": "..."}],
  "policies": {"monitoring_notice_version": "1.0", "recording_enabled": false},
  "providers": {"mdm": {"real_actions": false}, "remote_assist": {"real_media": false}},
  "external_dependencies_pending": ["Google Cloud project + Android Management API enterprise/service account", "..."]
}
```

`mock_pilot_ready` is true when no check has status `FAIL`. `real_vendor_ready` is always false in this release because the AMAPI/LiveKit/FCM/S3 integrations are stubs or untested.

### `GET /api/v1/admin/pilot/roles/`

Role counts and permission boundaries, readable by all four staff roles. Returns only the current user's email; other rows contain role, count and boundary text. There is no self-escalation endpoint.

### `GET /api/v1/admin/audit-logs/export/`

CSV export of the same append-only audit rows visible in `/api/v1/admin/audit-logs/`, for `SUPER_ADMIN`, `ORG_ADMIN` and `AUDITOR`. `SUPPORT_AGENT` gets `403`. Query params: `action`, `object_type`, `date_from`, `date_to`, `limit` (1–10000, default 10000). Headers: `text/csv`, `Content-Disposition: attachment`, `Cache-Control: no-store`. Cells beginning with `=`, `+`, `-` or `@` are escaped before writing. The export itself appends an `AUDIT_EXPORTED` audit row.

### `POST /api/v1/admin/pilot/assignments/<uuid>/reenrol/`

`SUPER_ADMIN` only; throttled at 10/minute. Body:

```json
{
  "assignment": "<same uuid as URL>",
  "reason": "Device reported lost by employee",
  "confirm": true,
  "confirmation_text": "RE-ENROL"
}
```

- Rejects revoked/non-ACTIVE assignments and inactive employees with `400`.
- In one transaction: revokes unused invitations, sets active/verified installations to `is_active=false`, `is_verified=false`, `push_token=null`, stops active assist sessions and expires pending ones, resets the assignment to `PENDING` with `requires_admin_approval=true`, and creates a fresh 72-hour invitation.
- Returns the new invitation with `raw_token_once` and `invite_url` **once**. Only the token hash and tail are stored. The raw token never appears in audit metadata.
- Appends `CREDENTIALS_REVOKED` and `RE_ENROLLED` installation events, assist stop events, and `RE_ENROL_*`/`REMOTE_ASSIST_STOPPED` audit rows. No row is deleted and employee status is unchanged.

## Settings

New environment variables are documented in `backend/.env.example` with dummy/default values: `DJANGO_SECURE_SSL_REDIRECT`, `DJANGO_SECURE_HSTS_SECONDS`, `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS`, `DJANGO_SECURE_HSTS_PRELOAD`, `DJANGO_SECURE_REFERRER_POLICY`, `DJANGO_SESSION_COOKIE_SECURE`, `DJANGO_CSRF_COOKIE_SECURE`, `DJANGO_CSRF_TRUSTED_ORIGINS`. With `DEBUG=True` the local development behaviour is unchanged.

## Admin UI

`/devices` is now a real paginated assignment table with search, role-aware Re-enrol dialog, typed confirmation and one-time invitation display. `/roles` shows real role counts and boundaries. `/policies` reads live policy values. `/pilot-readiness` shows live checks, policy values, pending external dependencies and a phase-by-phase manual checklist. `/audit-logs` has a working audited CSV export. Every sidebar item now opens a real backend-backed page; no `/placeholder` route remains.

## Host UI

The enrollment screen now shows the reviewable privacy notice version `VITE_MONITORING_NOTICE_VERSION` (default `1.0`) and submits that same version as `policy_version`. Help/About shows the notice version. The full notice text is in `host-app/src/components/PrivacyNotice.tsx`; it states the exact collection scope and that recording, hidden capture and permission bypass do not exist.
