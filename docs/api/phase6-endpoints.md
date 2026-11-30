# Phase 6 API Endpoints — In-app updates

All device endpoints require the device JWT (`Authorization: Bearer <device_access>`) **and** these headers on every call:

- `X-App-Version-Code`: integer `versionCode` of the currently installed app.
- `X-App-Package`: must equal `APP_PACKAGE_ID` (`com.trackingsystem.kavach` by default) and the package recorded on the installation.

A pending approval, revoked, suspended or otherwise non-`ACTIVE` assignment receives `403` **before any release metadata or URL is disclosed**. Invalid/missing headers receive `400`. Throttling uses the existing per-installation `device_event` scope.

## `GET /api/v1/app/updates/check/`

Returns at most the newest `PUBLISHED` release for the installation's own `release_channel`.

```json
{
  "update_available": true,
  "latest_version": "2.0.0",
  "latest_version_code": 20,
  "mandatory": false,
  "release_notes": "Phase 6 test release",
  "file_size": 2048,
  "sha256": "<64 hex chars>",
  "signing_cert_sha256": "<64 hex chars>",
  "download_url": "http://127.0.0.1:8000/api/v1/releases/download/?key=...&expires=...&sig=...",
  "signed_metadata": { "version_code": 20, "sha256": "...", "file_size": 2048, "package_name": "...", "channel": "development" },
  "metadata_signature": "<base64 Ed25519 signature or null>",
  "metadata_signature_status": "signed | skipped-no-key | signing-unavailable | no-update"
}
```

- `download_url` is a short-lived HMAC-signed URL (300 seconds). It is `null` when the device is up to date, no published release exists, or the device is not authorised.
- `mandatory` is true when the release has `is_mandatory=true` **or** the device's current code is below `minimum_supported_version`.
- `metadata_signature_status` is `signing-unavailable` on any key/loading error; the key path and error detail are never returned or logged.
- The signed payload is canonical JSON (`sort_keys=True`, no spaces). Verify it with the public key printed by `generate_update_signing_key`. The host app additionally verifies the APK's SHA-256 before opening the installer.

## `POST /api/v1/app/updates/download/`

Re-authorises the device, appends a `DOWNLOAD_AUTHORIZED` InstallationEvent with `source: in_app_update`, and returns JSON for the native installer:

```json
{ "download_url": "<signed URL>", "expires_in": 300, "sha256": "<64 hex chars>", "version_code": 20 }
```

`GET /api/v1/app/updates/download/` performs the same authorisation and then redirects to the signed URL (browser fallback) with `Cache-Control: no-store` and `Referrer-Policy: no-referrer`. No update available => `404`.

## `GET /api/v1/admin/updates/status/`

Permission: `IsReadOnlyStaff` (`SUPER_ADMIN`, `ORG_ADMIN`, and read-only `SUPPORT_AGENT`). `AUDITOR` and anonymous requests are rejected.

Each installation row contains `installation_id`, `assignment_id`, `employee`, `employee_code`, `device_label`, `channel`, `assignment_status`, `installed_version_code`, `latest_version_code`, `latest_version_name`, `update_available`, `update_status`, `last_error_at`.

`update_status` is derived only from server-side events/state: `Failed` (a later `INSTALL_ERROR` than the last install), `Installed` (`UPDATE_INSTALLED` for the latest code), `Downloaded` (`DOWNLOAD_AUTHORIZED` while an update is available), `Update available`, or `Up to date`. No device-reported status is trusted.

## `POST /api/v1/admin/releases/<id>/update_policy/`

Permission: `SUPER_ADMIN` or `ORG_ADMIN`. Body:

```json
{ "is_mandatory": true, "minimum_supported_version": 12 }
```

`minimum_supported_version` accepts a non-negative integer or `null`. Invalid types return `400`. The change and its metadata are written to the append-only `AuditLog` as `RELEASE_UPDATE_POLICY_CHANGED` in the same transaction.

## Optional signing key (development or production)

```powershell
cd D:\TrackingSystem\EmployeeMonitoringSystem\backend
.\venv\Scripts\python.exe manage.py generate_update_signing_key --output C:\Path\Outside\Repo\kavach-update-key.pem
```

The command refuses to write inside the repository, refuses to overwrite an existing key, prints **only the public key**, and never reads `backend/.env`. Set `UPDATE_SIGNING_PRIVATE_KEY` in `backend/.env` to the **path** (never the key text). Leaving it blank is valid for development; the API then says `skipped-no-key`. Rotate by generating a new path and updating the env path; never delete audit/event history.

## Host installation behaviour

The Android `AppUpdate` plugin downloads only the server-issued URL over HTTPS (plain HTTP is allowed only for `10.0.2.2`, `localhost` or `127.0.0.1` in dev), enforces a 200 MB cap, verifies SHA-256, and opens `ACTION_VIEW` through a `FileProvider`. There is **no** `PackageInstaller`/silent-install path. On Android 8+ the employee is first sent to **Settings → Install unknown apps** if permission is missing, then must tap **Download & install** again. Debug-key builds are labelled `Kavach DEV ONLY` and use the `-dev-only` version suffix.

Host build variables (documentation only; no secret values): `VITE_APP_VERSION_CODE` (integer matching the release code) and `VITE_APP_PACKAGE_ID`. The install dialog always states that the system installer will ask for confirmation.

## Production caveats

- `SITE_BASE_URL` must be the real HTTPS origin; the signed download URL must not be exposed over HTTP outside local dev.
- The public signing key should be embedded/verified in a future production build step; this phase proves the Ed25519 metadata signature and enforces APK SHA-256 in the native plugin.
- FCM/S3/real AMAPI/LiveKit remain provider stubs; see `docs/setup/SETUP_LOG.md`.
