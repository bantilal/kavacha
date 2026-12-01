# Phase 4 API Endpoints

All device endpoints require the device JWT from enrollment (`Authorization: Bearer <device_access>`).
Admin endpoints require an authenticated staff/admin session or admin JWT (`IsReadOnlyStaff`).
All timestamps are server-generated. Devices can never report `VERIFIED` or `ACTIVE` status.

## Device reporting

### `POST /api/v1/devices/events/`
Append-only installation event. Rate limit: 60/minute per installation (`device_event`).

Request:
```json
{ "event_type": "DOWNLOAD_COMPLETED", "metadata": { "version_code": "12" } }
```
Allowed `event_type` values: `DOWNLOAD_COMPLETED`, `INSTALL_ERROR`, `UPDATE_INSTALLED`, `APP_OPENED`.
`VERIFIED`/`ACTIVE` are rejected with `400 {"detail":"Devices cannot report verified or active status."}`.
Metadata keys are allow-listed (`error_code`, `message`, `version_code`, `previous_version_code`), values limited to 200 chars. Payloads over 8192 bytes are rejected (`400`).
`APP_OPENED` sets `first_launch_at` on first use and writes a server-side `FIRST_LAUNCH` event.
`INSTALL_ERROR` with a permission/blocked code raises `INSTALL_PERMISSION_REVOKED` alert (de-duplicated).
Response: `201 {"status":"RECORDED","event_type":"..."}`.

### `POST /api/v1/devices/heartbeat/`
Stores a health sample and clears offline state. Rate limit: 30/minute per installation (`heartbeat`).

Request:
```json
{ "version_code": 12, "os_version": "14", "device_model": "Pixel",
  "battery_pct": 80, "network_type": "wifi", "app_state": "FOREGROUND" }
```
`app_state` must be `FOREGROUND` or `BACKGROUND`; `battery_pct` must be 0-100; the body size cap applies.
A below-minimum published release version raises `VERSION_BELOW_MINIMUM` (LOW, de-duplicated).
Response: `200 {"status":"OK","server_time":"<ISO>"}`.

### `POST /api/v1/devices/push-token/`
Stores the FCM token on the installation. The token is never logged and is omitted from all serializers/events.
Request: `{"push_token":"<token>"}` (1-512 chars). Response: `200 {"status":"OK"}`.
The host app skips this endpoint when no FCM config is present; the `fcm` push backend is a production-phase stub.

## Admin read endpoints

### `GET /api/v1/devices/status/`
Device-authenticated status for the Home shell. Non-sensitive fields only: `assignment_status`, `installation_active`, `is_verified`, `is_offline`, `employee_first_name`, `organization`, `installed_version_code/name`, `latest_version_name`, `device_model`, `last_sync_at`, `update_available`. No email, phone, files, contacts or location. `last_sync_at` is a server timestamp; the response never grants device trust (`VERIFIED`/`ACTIVE` remain server/admin-only).

### `GET /api/v1/admin/distribution/`
A8 stage matrix. Each row includes `stage`, `badge`, `invited`, `link_opened`, `downloaded`, `installed`, `first_launch`, `awaiting_approval`, `active`, `is_offline`, `update_available`, `verification_failed`, `revoked`, `last_heartbeat_at`, `installed_version_code`, `device_model`. A download alone yields `DOWNLOADED`, never `ACTIVE`.

### `GET /api/v1/admin/device-assignments/<id>/timeline/`
Returns `events`, `badge`, `status`, `last_heartbeat` (server timestamp, version, OS, model, battery, network, app state) and `installed_version_code`.

### `GET /api/v1/admin/dashboard/summary/`
Adds `offline`, `funnel` (`invited`, `link_opened`, `downloaded`, `installed`, `awaiting_approval`, `active`, `offline`) and `recent_activity` to the Phase 1 counts. `alerts` counts unresolved alerts.

### `GET /api/v1/admin/security/recent-alerts/`
Polling fallback for live notifications: up to 20 unresolved alerts. Response: `{"results":[...]}`.

## Live notifications

Preferred: `WS /ws/admin/notifications/?auth=first`, then first frame `{"type":"auth","token":"<admin JWT>"}`. The admin panel uses this flow so the JWT never appears in the URL or dev-server access log.
- The socket connects but stays unauthenticated until the first frame: `{"type":"auth_required"}`, then `{"type":"connected"}` on success; invalid credentials receive `{"type":"auth_failed"}` and close `4401`.
- Missing credentials (no `auth=first` and no `token`) are rejected before accept (close `4401`). Legacy `?token=<admin JWT>` still works for old clients but dev access logs will show the query string; production must use first-message auth or a header, never a query token.
- Valid admin JWT (`SUPER_ADMIN`/`ORG_ADMIN`) only; `daphne` (first in `INSTALLED_APPS`) makes the route work under `manage.py runserver`.
- New alerts arrive as `{"type":"alert","alert":{"id","alert_type","severity","details","created_at"}}`.
- Dev uses an in-memory Channels layer (single process). If the socket drops, the admin panel polls `/api/v1/admin/security/recent-alerts/` every 15 s with exponential-backoff reconnect. Redis/Celery is the production/Docker phase.

## Maintenance commands (Windows Task Scheduler in local/dev)

```powershell
cd D:\TrackingSystem\EmployeeMonitoringSystem\backend
.\venv\Scripts\python.exe manage.py check_offline_devices   # hourly; --hours 24 override
.\venv\Scripts\python.exe manage.py prune_heartbeats        # daily; --days 90 override
```
`check_offline_devices` marks active/approval-pending/installed assignments with no recent heartbeat as offline and raises a de-duplicated LOW `DEVICE_OFFLINE` alert. It never deletes rows. `prune_heartbeats` deletes only `Heartbeat` rows older than the retention window; audit/event tables are append-only.
