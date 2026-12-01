# Phase 8 API Endpoints — Remote assist

## Safety model

Remote assist is a **signaling-only, MOCK provider** in development. `RemoteAssistProvider` defines `describe()` and `create_room()`; `MockSignaling` records a room name in memory and returns `token: null`, `join_url: null`, `real_media: false`, `recording: false`. `LiveKitStubProvider` refuses every call until a real LiveKit account is supplied; it never reads or logs the configured secret. There is no code path for screen, camera, microphone, keystroke, message, contact or location capture, and no recording flag anywhere.

Every session requires an explicit admin request **and** fresh employee consent for that session. `VIEW_ONLY` is the default. `CONTROL` must be requested by the admin, and the employee must both enable the Android accessibility service themselves and submit `accessibility_consent: true` plus device-attested `accessibility_enabled: true`. The employee's visible **Stop** endpoint works only for their own active session; admins can also stop.

All state transitions write append-only `AssistEvent` rows, `InstallationEvent` rows, and audit entries in the same transaction. Device principals never become `AuditLog.actor` foreign keys; device-originated entries record `metadata.actor = "employee-device"`.

## Admin endpoints

`GET/POST /api/v1/admin/remote-assist/sessions/`

- GET: `SUPER_ADMIN`, `ORG_ADMIN`, `SUPPORT_AGENT`, `AUDITOR`. Returns `provider`, `max_minutes`, `consent_version` and every session (employee/device, status, requested/active mode, reason, consent and stop times, provider room, `recording_enabled: false`).
- POST: `SUPER_ADMIN`, `ORG_ADMIN`, `SUPPORT_AGENT` only. Body:
  ```json
  { "installation_id": "<uuid>", "mode": "VIEW_ONLY", "reason": "Help with CRM setup", "duration_minutes": 15 }
  ```
  Reasons are 8–500 chars; duration is 1–`REMOTE_ASSIST_MAX_MINUTES` (capped at 60). Only active, verified installations with an ACTIVE assignment are accepted. A second pending/active session for the same installation returns `409`.

`POST /api/v1/admin/remote-assist/sessions/<id>/stop/` — admin stop, `SUPER_ADMIN`/`ORG_ADMIN`/`SUPPORT_AGENT`, only for `ACTIVE`.

`GET /api/v1/admin/remote-assist/sessions/<id>/events/` — append-only event timeline with actor, metadata and timestamps; auditors may read it.

## Device endpoints (device JWT)

All use `InstallationRateThrottle` and are strictly scoped to `request.user.installation`.

- `GET /api/v1/devices/remote-assist/pending/`: returns this device's pending request plus the provider status, or `session: null`. An expired pending request is marked `EXPIRED` and hidden.
- `POST /api/v1/devices/remote-assist/consent/`:
  ```json
  {
    "session_id": "<uuid>", "consent": true, "consent_version": "1.0",
    "mode": "VIEW_ONLY", "accessibility_consent": false, "accessibility_enabled": false
  }
  ```
  `consent: false` declines immediately. Any `record`/`recording` field is rejected with `400`. Unknown/old consent versions are rejected. `CONTROL` requires the matching requested mode plus both explicit accessibility booleans. On success the session becomes `ACTIVE`, `expires_at` restarts from now, and the response includes the mock room and `recording_enabled: false`.
- `POST /api/v1/devices/remote-assist/stop/`: `{ "session_id": "<uuid>", "reason": "..." }`. Only the owning device can stop its active session.
- `GET /api/v1/devices/remote-assist/active/`: returns only this installation's active session and provider status.

## Settings and external accounts

- `REMOTE_ASSIST_PROVIDER=mock` (default) or `livekit` (stub). `REMOTE_ASSIST_MAX_MINUTES` defaults to 15 and is clamped to 1–60. `REMOTE_ASSIST_CONSENT_VERSION` defaults to `1.0`.
- `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` are documented in `.env.example` with blank/dummy values only. Supplying them does not enable real signaling: the stub still refuses until an owner implements and approves the provider.

## Admin and host UI

`/remote-assist` is now a real page: provider banner, request form, live 5-second refresh, per-device session table, event timeline, read-only role handling and admin Stop. `/integrations` reads the live remote-assist provider status instead of a hard-coded "Phase 8" placeholder.

Host app: an **Assist** tab shows the pending request, consent checkboxes, accessibility settings opener/status check, active-session details and a visible Stop button. A sticky banner is shown on every tab during an active session, and `RemoteAssistPlugin.java` shows a persistent Android notification (Android 13+ prompts for notification permission). `KavachAssistAccessibilityService` is a user-toggled consent signal configured with `canRetrieveWindowContent=false`; its event callback is intentionally empty. The host web fallback reports accessibility as unavailable and opens no media.

## Demo data

`manage.py seed_demo` is DEBUG-only. It now also creates a stopped VIEW_ONLY session with a full event trail, a pending VIEW_ONLY request, and a demo MOCK LOCK command with audit history. `manage.py seed_demo --reset` removes only demo-owned remote-assist/MDM rows along with the existing EMP-100x demo data; real rows and role accounts are untouched.
