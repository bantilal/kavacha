# Kavach emulator / local pilot checklist

Run the backend on `0.0.0.0:8000` and build the debug APK with `scripts\rebuild-host-debug.ps1` (`CAP_DEV=1`, debug only). Use `10.0.2.2` from the Android emulator. Do **not** use this checklist with a release build or without employee notice.

## Phase 0 — environment
- [ ] `manage.py check` => 0 issues.
- [ ] `pytest -q` => all tests pass.
- [ ] Admin `npm run lint` and `npm run build` pass.
- [ ] Host `npx tsc -p tsconfig.json --noEmit` and `npm run lint` pass.
- [ ] No `.env`, keystore, token or password appears in `git status`/logs.

## Phase 1 — auth / RBAC
- [ ] Login as SUPER_ADMIN, ORG_ADMIN, SUPPORT_AGENT and AUDITOR; roles show correctly in admin.
- [ ] AUDITOR cannot create/change records; SUPPORT_AGENT is read-only on admin pages.
- [ ] No token => `401`, wrong role => `403`.
- [ ] Sensitive admin actions appear in `/audit-logs` with actor and timestamp.

## Phase 2 — releases / invitations
- [ ] Debug APK uploaded as a DRAFT development release with real SHA-256/size.
- [ ] Publish, create an invitation, open link; first name is masked.
- [ ] Download URL expires and replay after expiry is refused.
- [ ] Revoke invitation; validate returns the same generic error as expired/unknown.
- [ ] No S3/R2 call is made (`STORAGE_BACKEND=local`).

## Phase 3 — enrollment / verification
- [ ] Invite → OTP → key verification → admin approval → device token claim works.
- [ ] OTP has 5 attempts, resend cooldown and expiry; raw OTP is never logged.
- [ ] Pending approval returns no device tokens; revoked/verified-elsewhere key is refused.
- [ ] A second device cannot reuse the same key fingerprint for a different assignment.
- [ ] Startup routing: invite → pending → home; force-stop/reopen preserves state.

## Phase 4 — installation tracking / live alerts
- [ ] `APP_OPENED` records first launch; download alone never means installed.
- [ ] Heartbeat arrives; offline badge appears only from the server task, not a device report.
- [ ] Device cannot report `VERIFIED`/`ACTIVE`; oversized/unknown metadata is rejected.
- [ ] Admin live toast appears via `/ws/admin/notifications/?auth=first`; server log has no token in URL.
- [ ] Polling fallback shows recent alerts when WebSocket is unavailable.
- [ ] Local Windows Task Scheduler tasks run `check_offline_devices` and `prune_heartbeats`.

## Phase 6 — in-app updates
- [ ] Launcher label is `Kavach DEV ONLY`; debug suffix is visible in About.
- [ ] Updates tab shows a real check result for the installed version code/package.
- [ ] Dialog shows release notes, checksum and **Download & install**; Android installer confirmation is visible.
- [ ] Wrong SHA-256 never opens the installer; revoked assignment gets `403` before metadata is returned.
- [ ] Admin Releases/Distribution show real adoption badges from `/admin/updates/status/`.
- [ ] No silent install/PackageInstaller path is used.

## Phase 5 — work monitoring / privacy
- [ ] Privacy tab loads live notice version, scope and forbidden list.
- [ ] BYOD pause blocks heartbeat and usage on the server; company-device pause is refused.
- [ ] Usage access is opt-in; granting it syncs only admin-approved packages and daily seconds.
- [ ] Personal app names, messages, contacts, locations and keystrokes never appear anywhere.
- [ ] Export request returns real JSON after approval; delete request removes samples but keeps audit history.
- [ ] Admin `/monitoring` and `/privacy` show real demo/live data with role-aware controls.

## Phase 7 — MDM
- [ ] Admin `/mdm` shows `MOCK provider` and no real device action.
- [ ] BYOD rows have no LOCK/WIPE/RESET; direct API call with BYOD installation returns `403`.
- [ ] Typed `WIPE` enables the button; reason + confirm + audit + append-only command history are present.
- [ ] `MDM_PROVIDER=amapi` returns 502 with the vendor-choice message and issues no command row.
- [ ] Help/About states BYOD work-scope vs company-managed MOCK provider.

## Phase 8 — remote assist
- [ ] Admin `/remote-assist` shows `MOCK provider`, request form, sessions and event timeline.
- [ ] Request leaves session `REQUESTED`; device Assist tab sees the pending request.
- [ ] Employee Decline immediately ends the request; Approve requires a fresh consent checkbox.
- [ ] CONTROL is blocked until the employee opens Android Settings and enables **Kavach Assist**.
- [ ] Active session shows sticky banner plus persistent notification; Stop works from device and admin.
- [ ] No recording field, screen capture, camera, microphone or silent access exists.
- [ ] `/integrations` shows LiveKit as `MOCK provider` and lists the exact keys still needed.

## Phase 9 — hardening / pilot
- [ ] Admin `/pilot-readiness` has no `FAIL`; `MOCK pilot READY`, `REAL vendors NOT READY`.
- [ ] `/roles` shows all four roles with real counts; AUDITOR can read but not change.
- [ ] `/policies` shows server versions/scopes; they match the host notice and consent payloads.
- [ ] `/audit-logs` export downloads CSV and adds an `AUDIT_EXPORTED` row.
- [ ] On an ACTIVE assignment, Devices → Re-enrol requires SUPER_ADMIN, reason and typed `RE-ENROL`.
- [ ] After re-enrol: old credentials cannot claim tokens, old push token is cleared, active assist session stops, assignment is PENDING, new one-time invitation works, no rows deleted.
- [ ] `manage.py check --deploy` with `DJANGO_DEBUG=False` has no custom `pilot.E*` errors when production settings are supplied.
- [ ] No real AMAPI/LiveKit/FCM/S3 call was made and no credential was read from disk.
