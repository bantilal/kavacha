# Phase 5 API Endpoints — Work monitoring and privacy

## Scope (enforced server-side, not by the device)

Work monitoring is active only when the assignment is `ACTIVE`, the installation is verified/active, the latest `ConsentRecord` is not revoked, and its scope is exactly `device_status, app_version, approved_work_apps`. `POST /api/v1/enrollment/consent/` now rejects unknown or missing scopes with `400`; the accepted consent is written to `ConsentRecord` and `CONSENT_ACCEPTED`.

Collected categories: device status, app version, battery percentage, network **type** (wifi/cellular/ethernet/vpn/other), and daily foreground seconds for server-approved work apps only.

Never collected: message content, personal app usage, photos, contacts, keystrokes, location history or passwords. Host code and native plugin contain no camera/mic/screen-capture path and no OS-permission bypass.

## Device endpoints

All require the device JWT (`Authorization: Bearer <device_access>`) and use the `device_event` throttle keyed by installation.

### `GET /api/v1/devices/monitoring/config/`
Returns `monitoring_enabled`, `reason`, `ownership_type`, `assignment_status`, `consent_active`, `consent_policy_version`, `privacy_notice_version`, `paused`, `pause_until`, `pause_reason`, `can_pause`, `collection`, `forbidden`, `retention_days`, `approved_apps`, and server `server_time`. Approved-app labels come only from the server allow-list. When monitoring is inactive, `approved_apps` is empty.

### `POST /api/v1/devices/monitoring/pause/`
Body `{ "paused": true, "duration_minutes": 60, "reason": "..." }` (duration 1–1440). `paused: false` resumes. Available **only for BYOD** (company-owned devices get `403`). Writes `MONITORING_PAUSED`/`MONITORING_RESUMED` installation events and `MONITORING_PAUSED_BY_EMPLOYEE`/`..._RESUMED_...` audit entries. Pausing also stops heartbeats and usage sync (`202 SKIPPED`).

### `POST /api/v1/devices/monitoring/usage/`
Body `{ "date": "YYYY-MM-DD", "apps": [{ "package_name": "com…", "foreground_seconds": 1800 }] }`. Date must be today or within `WORK_USAGE_MAX_DAYS_OLD`; at most `WORK_USAGE_MAX_APPS` entries. Packages not on the active allow-list, invalid seconds or oversized payloads are rejected/skipped: only approved daily totals are stored, idempotently per `(installation, app, date)`. Returns `{"status":"RECORDED","stored":n,"skipped":n}` or `{"status":"SKIPPED","reason":"..."}`.

### `POST /api/v1/devices/heartbeat/`
Existing endpoint now enforces consent/pause: inactive devices still update `last_seen_at` but return `{"status":"SKIPPED","reason":"..."}` and store no sample. Allowed fields remain `version_code`, `battery_pct`, `network_type`, `app_state`, `os_version`, `device_model`.

### `GET/POST /api/v1/devices/privacy/requests/`
`GET` lists this installation's requests (`id`, `request_type`, `status`, `reason`, `created_at`, `resolved_at`). `POST` with `request_type` `EXPORT` or `DELETE` creates a `PENDING` request, appends `PRIVACY_REQUEST_CREATED` and an audit entry in the same transaction. The device cannot approve or execute its own request.

## Admin endpoints

`IsReadOnlyStaff` for GET (SUPER_ADMIN/ORG_ADMIN/SUPPORT_AGENT); `IsAdminRole` (SUPER_ADMIN/ORG_ADMIN) for mutations.

- `GET /api/v1/admin/monitoring/summary/`: real installations with consent/pause state, last heartbeat, version, battery, network type, app state, today's approved-app foreground seconds and last usage sync. No message/personal fields.
- `GET/POST /api/v1/admin/monitoring/approved-apps/`: list or create the allow-list (`package_name`, `label`, `is_active`); creation is audited.
- `PATCH/DELETE /api/v1/admin/monitoring/approved-apps/<int:id>/`: enable/disable or delete. Deletion returns `409` when historical usage exists — disable instead.
- `GET /api/v1/admin/privacy/requests/`: all employee requests with employee/code and installation.
- `POST /api/v1/admin/privacy/requests/<uuid:id>/decision/`: `{"decision":"APPROVED"|"REJECTED"}`; audited.
- `POST /api/v1/admin/privacy/requests/<uuid:id>/complete/`: only for `APPROVED`. `EXPORT` returns JSON with the real `device_status`, `app_version`, battery, network and approved-app usage categories. `DELETE` removes only `Heartbeat` and `ForegroundUsage` rows for that installation. `AuditLog`, `InstallationEvent` and the request record remain.
- `GET /api/v1/admin/privacy/retention/`: configured retention days, current sample counts, pending requests, append-only list and maintenance commands.

## Retention and maintenance

`MONITORING_RETENTION_DAYS` (default 90) and `HEARTBEAT_RETENTION_DAYS` (default 90) are independent. Run `manage.py prune_monitoring_data [--days N] [--dry-run]` and `manage.py prune_heartbeats` from Windows Task Scheduler (dev) or a scheduled container job (production). Pruning writes `MONITORING_DATA_PRUNED` audit entries. No Redis/Celery/Docker is required for development.

## Host behaviour

`MonitoringPlugin.java` reports battery/network type/device model/OS version and daily foreground seconds **only for packages supplied by the server allow-list**. Usage stats access is an opt-in Android Settings permission opened from the Privacy tab; when not granted the app says so and sends nothing. The web fallback returns empty data. Debug builds remain labelled `Kavach DEV ONLY`.

`manage.py seed_demo` is DEBUG-only and creates realistic demo employees, devices, releases, heartbeats, alerts, consent, a paused BYOD device and work-app usage. `manage.py seed_demo --reset` removes only EMP-100x demo rows, `demo/` releases and seed-marked audit entries; it never touches real records or role accounts.
