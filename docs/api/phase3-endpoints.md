# Phase 3 Enrollment API

Base: `/api/v1/enrollment/` (public, throttled `enrollment` scope) and `/api/v1/devices/` (device JWT).

## Public Enrollment

### POST /api/v1/enrollment/start/
Starts enrollment for a valid invitation token.
- Body: `{token, app_package, version_code, public_key}` (PEM public key)
- Validates invitation active/not expired/not revoked; app package matches `APP_PACKAGE_ID`.
- Creates/updates `DeviceInstallation` by key fingerprint; creates `FIRST_LAUNCH` event; moves assignment to `ENROLLMENT_PENDING` as needed.
- Response: `{installation_id, status}`

### POST /api/v1/enrollment/otp/send/
Sends OTP to admin-registered employee email.
- Body: `{token, installation_id}`
- OTP stored as hash only; 10 min expiry; 5 attempts; resend cooldown.
- Writes `InstallationEvent` + `AuditLog` `OTP_SENT` metadata `{channel: email|dev_display, dev_mode: bool}` (no raw code).
- Normal response: `{status:"OTP_SENT"}`
- Local dev only (`DEBUG=True` and `DEV_SHOW_OTP=True`): also returns `{status, dev_mode:true, dev_otp:"123456"}`. Raw OTP never logged/audited/stored.

### POST /api/v1/enrollment/otp/verify/
- Body: `{token, installation_id, code}`
- Verifies hash; increments attempts; lockout at max attempts creates `SecurityAlert` `OTP_LOCKOUT` and `OTP_FAILED` event.
- Response: `{status:"OTP_VERIFIED"}` or generic failure.

### POST /api/v1/enrollment/challenge/
- Body: `{token, installation_id}`
- Returns fresh single-use nonce for device key signature. Works for claimable invitation (including redeemed pending approval) unless revoked/suspended.
- Response: `{nonce, expires_at}`

### POST /api/v1/enrollment/complete/
- Body: `{token, installation_id, nonce, signature}` (base64 signature over nonce)
- Verifies OTP consumed, nonce single-use/not expired, signature against stored public key.
- BYOD/admin-approval/company-policy-managed-check-hook: sets `ADMIN_APPROVAL_PENDING`, installation inactive, no device tokens.
- Allowed active path: sets `ACTIVE`, installation active+verified, redeems invitation, returns device tokens.
- Response: `{status, installation_id, active, device_tokens?}`

### POST /api/v1/enrollment/consent/
- Body: `{token, installation_id, policy_version, scope[]}`
- Creates append-only `ConsentRecord`; writes `CONSENT_ACCEPTED` event.

### POST /api/v1/enrollment/claim-credentials/
Poll-safe credential claim after approval.
- Body: `{token, installation_id, nonce, signature}`
- Reuses challenge/signature verification; nonce single-use; throttled; audit+event.
- `ADMIN_APPROVAL_PENDING`: returns `{status:"PENDING", detail:"Awaiting admin approval."}` with no tokens.
- `REVOKED/VERIFICATION_FAILED/SUSPENDED`: generic 403, no tokens.
- `ACTIVE` + installation verified: verifies signature, marks challenge used, activates installation, writes `ENROLLMENT_COMPLETED` (via claim_credentials) + `AuditLog` `DEVICE_CREDENTIALS_CLAIMED`, returns `{status:"ACTIVE", device_tokens, installation_id}`.
- Bad signature/expired nonce: 400 generic, `VERIFICATION_FAILED` event; bad signature also creates `INVALID_SIGNATURE` alert.

## Device Authenticated

### GET /api/v1/devices/status/
- Auth: `Authorization: Bearer <device_access_jwt>`
- Rejects inactive/unverified/revoked/suspended installation.
- Response: `{assignment_status, installation_active, is_verified}`

## Admin (Phase 3 additions)

- `GET /api/v1/admin/device-assignments/pending-approvals/` - ORG_ADMIN/IT_SUPPORT; list pending BYOD/admin approvals.
- `POST /api/v1/admin/device-assignments/{id}/approve/` - approve pending; creates audit/event.
- `POST /api/v1/admin/device-assignments/{id}/reject/` - reject pending; creates audit/event.
- `POST /api/v1/admin/device-assignments/{id}/revoke/` - revoke active/pending; device JWT rejected immediately.
- `GET /api/v1/admin/device-assignments/{id}/timeline/` - installation events timeline.
- `GET /api/v1/admin/security/alerts/` - security alerts (filters supported by view).
- `POST /api/v1/admin/security/alerts/{id}/resolve/` - resolve alert.

## Security Notes
- Invitation/OTP/challenge secrets are never stored raw (hash/nonces as designed). Raw OTP never in logs/audit/events/DB.
- Public endpoints throttled (`enrollment` scope). Generic errors avoid oracle leakage.
- Audit log and installation events append-only; sensitive actions audited in same transaction where applicable.
- `DEV_SHOW_OTP` is local-dev only; startup fails if enabled while `DEBUG=False`.

## Invitation regenerate rule (diagnosed 2026-11-29)
- `POST /api/v1/admin/enrollment-invitations/{id}/regenerate/` returns 400 with exact body `{"detail":"Cannot regenerate a used/revoked invitation."}` (57 bytes) when the invitation has `redeemed_at` or `revoked_at` set. Create a fresh invitation with `POST /api/v1/admin/enrollment-invitations/` instead.
- Rule matrix: regenerate denies `USED` (redeemed) and `REVOKED` invitations; it allows `ACTIVE`/`EXPIRED` ones (expiry reset to 72h) and does not check assignment (`ACTIVE`/`PENDING`/`REVOKED`) or employee (`INVITED`/`ACTIVE`) status. Create denies only `assignment.status == REVOKED`; it does not check employee status. Denial of used/revoked invitations is correct by design: consumed secrets and completed enrollments must not be silently reused; production re-enrol for ACTIVE employees remains an explicit audited admin action (Phase 7).
- DEBUG-only test reset: `python manage.py prepare_test_enrollment --employee-code <CODE> --reset` revokes active/verified installations, resets the assignment to `PENDING`/`BYOD`/approval-required and the employee to `INVITED`, revokes unused invitations, audits every change (`TEST_RESET_*`), and never deletes rows. Refuses to run when `DEBUG=False`.
