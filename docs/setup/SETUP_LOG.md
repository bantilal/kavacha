# Kavach Phase 0 Setup Log

Date: 2026-11-28 18:41 
Root: D:\TrackingSystem\EmployeeMonitoringSystem
Package ID: com.trackingsystem.kavach

## Detected / Installed Versions
- Node: v22.16.0 (`C:\Program Files\nodejs\node.exe`)
- npm: 10.9.2
- Python: 3.13.4 (`C:\Python313\python.exe`) - used via backend venv
- pip (venv): 26.3
- Git: 2.50.0.windows.1
- VS Code: 1.147.0
- PostgreSQL: 17.6 (`C:\Program Files\PostgreSQL\17\bin\psql.exe`), service `postgresql-x64-17` Running
- Android Studio: installed at `C:\Program Files\Android\Android Studio`
- JBR/Java: OpenJDK 25.0.4.1 (AS jbr)
- adb: 1.0.41 / platform-tools 37.0.3
- sdkmanager/android CLI: 1.1.16919734 (cmdline-tools/latest 23.0.0)
- Android SDK: `D:\TrackingSystem\Android\SDK` (build-tools 36.0.0, platforms/android-37.0, emulator 37.3.10)

## Environment Variables (USER)
- ANDROID_HOME=D:\TrackingSystem\Android\SDK
- ANDROID_SDK_ROOT=D:\TrackingSystem\Android\SDK
- ANDROID_AVD_HOME=D:\TrackingSystem\Android\AVD
- JAVA_HOME=C:\Program Files\Android\Android Studio\jbr
- PATH appended: SDK platform-tools, cmdline-tools\latest\bin, emulator, jbr\bin, PostgreSQL\17\bin
- Old USER PATH backup: `D:\TrackingSystem\path_backup.txt`

## Commands Run (key)
- `git init` in EmployeeMonitoringSystem
- Created `.gitignore`
- `npm create vite@latest admin-panel -- --template react-ts` + `npm install`
- `npm install axios react-router-dom @tanstack/react-query lucide-react recharts` (admin-panel)
- `npm create vite@latest host-app -- --template react-ts` + `npm install`
- `npm install axios react-router-dom @tanstack/react-query lucide-react @capacitor/core @capacitor/android -D @capacitor/cli` (host-app)
- `npm run build` (host-app) - pass
- `npx cap init "Kavach Host" "com.trackingsystem.kavach" --web-dir=dist`
- `NODE_OPTIONS=--experimental-strip-types npx cap add android` (Node 22 TS config workaround)
- `NODE_OPTIONS=--experimental-strip-types npx cap sync android`
- `npm run build` (admin-panel) - pass
- `python -m venv backend\venv`; upgraded pip to 26.3
- Installed backend packages: django, djangorestframework, django-cors-headers, psycopg[binary], python-dotenv, pillow, boto3, django-storages, djangorestframework-simplejwt
- `pip freeze > requirements.txt`
- `django-admin startproject config .`
- Created 10 apps under `backend/apps`: accounts, employees, devices, app_releases, app_distribution, device_enrollment, installation_events, monitoring, security, audit_logs; patched `name = "apps.<app>"`
- Configured settings: env vars, PostgreSQL, DRF, CORS, JWT, local apps
- Added `GET /api/v1/health/` returning `{"status":"ok"}`
- `python manage.py check` - pass (0 issues)
- Created `backend/.env` (DATABASE_PASSWORD=CHANGE_ME, random SECRET_KEY) and `.env.example` files
- Did NOT create DB / run migrate / runserver - pending real PostgreSQL password

## Issues / Workarounds
- `sdkmanager --licenses` deprecated by Android CLI; `--list_installed` confirms required SDK components present.
- `npx cap add android` failed with TS 7 / Node 22 config loader; workaround: `NODE_OPTIONS=--experimental-strip-types`.
- PostgreSQL password not provided: DB create + migrate deferred by user instruction.


## Phase 1 - Auth/RBAC/Employees/DeviceAssignments/Audit (2026-11-29)
- DB: used existing empty `employee_monitoring_db` (user reset/schema handled externally); DATABASE_NAME kept as configured in backend/.env (not read/printed).
- Migrations: `manage.py migrate` applied accounts, admin, auth, contenttypes, sessions, token_blacklist, audit_logs, employees, devices. OK.
- `manage.py check`: System check identified no issues (0 silenced).
- Tests: `pytest -q` => `8 passed in 28.40s` (login, generic failure, wrong role 403, employee create audit, audit append-only, suspend, revoke, pagination).
- `seed_demo`: created role users (SUPER_ADMIN/ORG_ADMIN/SUPPORT_AGENT/AUDITOR) and 7 sample employees+assignments. Passwords printed once to console (not stored).
- API smoke (runserver 127.0.0.1:8001): POST /api/v1/auth/login/ => 200 with access/refresh/user; GET /api/v1/auth/me/ => 200 ORG_ADMIN; GET /api/v1/admin/employees/ with token => 200 count 7; without token => 401.
- Admin panel: `npm run lint` PASS; `npm run build` PASS; `npm run dev -- --host 127.0.0.1 --port 5173` => HTTP 200.
- Notes: access token in memory, refresh in sessionStorage (tradeoff documented in code); audit log append-only enforced in model+admin; CORS limited to localhost/127.0.0.1:5173.


## Phase 2 - Releases, private storage, invitations, download auth (2026-11-29, branch phase-2)
- Models/migrations: AppRelease (unique pkg/platform/channel/version, status DRAFT/PUBLISHED/ROLLED_BACK), EnrollmentInvitation (token_hash only, tail, expiry/redeem/revoke), AppDistribution, InstallationEvent (append-only). Migrations applied to employee_monitoring_db.
- Storage: `apps/app_releases/storage.py` LocalPrivateStorage under `backend/private_media/` (gitignored), HMAC-signed expiring download URLs served by `/api/v1/releases/download/`; S3/R2 adapter present but **UNTESTED** (`STORAGE_BACKEND=s3`).
- APK validation: size/zip/AndroidManifest checks; SHA-256 server-side; metadata via aapt2/apksigner from `D:\TrackingSystem\Android\SDKuild-tools.0.0` when available, androguard fallback (installed in venv). Rejects package mismatch and non-increasing versionCode per channel.
- Admin endpoints: releases upload/list/retrieve/publish/rollback; invitations create/list/regenerate/revoke; distribution status. Public (AllowAny, 10/min, no-store+no-referrer): invite validate (masked first name only), download authorize (ACTIVE/INVITED, assignment not revoked, published release, 5-min signed URL + sha256/size/version). Generic error for expired/revoked/unknown.
- Admin UI: Enrollment (A6/A8 basic), Releases (A7), Distribution (A8 basic) with loading/empty/error states and role-aware actions; raw invite link shown once with warning.
- Android signing: release signingConfig reads `host-app/android/keystore.properties` (gitignored) or env vars; `keystore.properties.example` added; `scripts/build-release.ps1`; `.github/workflows/android-release.yml` (secrets by name only). **YOU DO**: generate keystore yourself; agent did not generate it.
- Evidence: `pytest -q` => 18 passed; admin-panel lint/build PASS; host-app `gradlew assembleDebug` BUILD SUCCESSFUL. Smoke (APIClient/runserver): debug APK uploaded as DRAFT dev (flagged DEV ONLY in notes), published, invitation created, validate 200 masked name, authorize 200 with 5-min signed URL+sha256+size+version, download 200 bytes match (4143350), revoke then validate 404, expired signed URL 404.
- Known: S3 adapter untested; SMS/email sending not implemented (mailto/copy only); distribution "Downloaded" based on DOWNLOAD_AUTHORIZED event (Phase 4 will refine).


## Phase 3 - Enrollment, Verification, and Admin Approval (2026-05-29, branch phase-3)

### Summary
- Added enrollment/verification models: `DeviceInstallation`, `OtpChallenge`, `EnrollmentChallenge`, `ConsentRecord`, `SecurityAlert`; expanded `InstallationEvent` types and `DeviceAssignment` statuses/transitions (`ENROLLMENT_PENDING`, `OTP_PENDING/VERIFIED`, `KEY_PENDING/VERIFIED`, `ADMIN_APPROVAL_PENDING`, `ACTIVE`, `REJECTED`, `REVOKED`, `VERIFICATION_FAILED`).
- Public enrollment endpoints: start, OTP send/verify, challenge, complete, consent, claim-credentials. Device JWT auth for `/api/v1/devices/status/`. Admin endpoints for pending approvals, approve/reject/revoke, timeline, security alerts.
- OTP: hash-only storage, 10 min expiry, 5 attempts lockout+SecurityAlert, resend cooldown, console email backend default. `DEV_SHOW_OTP` (default false) can return dev OTP in send response only when `DEBUG=True`; startup refuses `DEV_SHOW_OTP=True` when `DEBUG=False`. Raw OTP never logged/audited/events/DB.
- Claim-credentials: polling-safe; reuses fresh challenge+signature; single-use nonce, throttled, audit+event. Pending returns no tokens; approved+verified+ACTIVE returns device tokens; bad signature/revoked/suspended/rejected returns no tokens.
- Host app: enrollment screens (Invite/OTP/Pending/Home), Android Keystore EnrollmentPlugin for keypair/signature, debug cleartext for local dev. Pending screen polls claim-credentials every ~12s after approval and stores device tokens on success. OTP screen shows dev OTP box only when API response includes `dev_otp`.
- Admin panel: pending approvals/timeline/security center UI updates; timeline labels OTP as "OTP generated (dev display)" or "OTP sent by email" with dev badge.

### Caveats
- Host-app token storage MVP uses Capacitor Preferences; production should use Keystore-backed EncryptedSharedPreferences.
- Company ownership managed-device hook is a stub (`is_managed_device()` true for Phase 3/7 hook).
- `DEV_SHOW_OTP` is local-dev only. User must set `DEV_SHOW_OTP=True` in local `backend/.env` if desired; do not enable in production.

### Verification (to be updated by final run)
- pytest, admin lint/build, host-app build/cap sync/assembleDebug run recorded in final PASS/FAIL report.


### Emulator/local backend connectivity note (phase-3-emulator-fixes)
- `backend/.env` (local only, do not commit): set `DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,10.0.2.2` and include Capacitor origins in `CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost,https://localhost,capacitor://localhost`.
- Run backend for emulator access: `python manage.py runserver 0.0.0.0:8000`
- Host app default API base: `http://10.0.2.2:8000/api/v1` (Android emulator host alias). Override with `host-app/.env` `VITE_API_BASE_URL=...`.
- Health endpoints: `/health/` and `/api/v1/health/` return `{"status":"ok"}`.

### Capacitor WebView mixed-content fix (debug only)
- Symptom: Chrome in emulator reaches `http://10.0.2.2:8000`, but Capacitor app shows "Cannot reach server" and backend receives no request. Cause: Capacitor default WebView origin is `https://localhost` (androidScheme=https); requesting `http://10.0.2.2:8000` is mixed content and blocked by WebView.
- **Debug/dev only**: set `CAP_DEV=1` before building so `host-app/capacitor.config.ts` uses `server.androidScheme='http'`, `server.cleartext=true`, `server.allowNavigation` for 10.0.2.2/localhost, and `android.allowMixedContent=true`. WebView origin becomes `http://localhost`, matching backend CORS default.
- **Release/production**: do NOT set `CAP_DEV`. Config keeps `androidScheme='https'` and no mixed content. Production API should be HTTPS with proper CORS.
- **Exact rebuild commands (run on machine where Rolldown build is not blocked by Application Control):**
  ```powershell
  cd D:\TrackingSystem\EmployeeMonitoringSystem\host-app
  $env:NODE_OPTIONS="--experimental-strip-types"
  $env:CAP_DEV="1"                      # DEBUG/DEV ONLY - do not use for release
  npm run build
  npx cap sync android
  cd android
  $env:JAVA_HOME='C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot'  # adjust
  $env:ANDROID_HOME='D:\TrackingSystem\Android\SDK'
  .\gradlew.bat assembleDebug
  adb install -r appuild\outputspk\debugpp-debug.apk
  ```
- Verify merged debug manifest includes `android:networkSecurityConfig="@xml/network_security_config"` and debug res has 10.0.2.2/localhost/127.0.0.1 cleartext domains: `host-app/android/app/build/intermediates/merged_manifests/debug/processDebugManifest/AndroidManifest.xml`.
- DEBUG diagnostics screen now shows page origin (`window.location.origin`), API base, build stamp, and Test server button.

### Invitation regenerate 400 and DEBUG-only test reset (phase-3-emulator-fixes, 2026-11-29)
- Reproduced `POST /api/v1/admin/enrollment-invitations/<id>/regenerate/` for an EMP-1006 invitation in `REVOKED` state: HTTP 400, exact body `{"detail":"Cannot regenerate a used/revoked invitation."}` (57 bytes). `EnrollmentInvitationViewSet._regenerate` rejects `revoked_at` or `redeemed_at` by design; a used/revoked secret must not be silently reused. Create rejects only `assignment.status == REVOKED`; regenerate does not check assignment/employee status and allows `EXPIRED` invitations (expiry reset to 72h).
- Admin Enrollment page: server error detail is shown inline (`role="alert"`) for create/regenerate/revoke failures; Regenerate is disabled with a tooltip for `USED`/`REVOKED` invitations.
- `python manage.py prepare_test_enrollment --employee-code <CODE> --reset` is DEBUG-only and refuses when `DEBUG=False`. It revokes active/verified installations (device credentials), sets assignment to `PENDING`/`BYOD`/`requires_admin_approval=True`, employee to `INVITED`, revokes unused invitations, writes a `TEST_RESET_*` AuditLog entry per change, and deletes no rows. Default behaviour without `--reset` is unchanged.
- Production re-enrol of an ACTIVE employee is still not implemented; it must be an explicit audited admin action (Phase 7 candidate).


## Phase 4 - Installation Tracking, Heartbeat, Status Engine and Live Alerts (2026-11-29, branch phase-4)
- Base: branched from `phase-3-emulator-fixes` (not `main`, which lacks the emulator fixes). Do not merge to `main`.
- Migrations applied only to `employee_monitoring_db`: `Heartbeat` (bounded retention), `DeviceInstallation.push_token` (nullable, never logged), `DeviceAssignment.is_offline/offline_since`, new event types (`DOWNLOAD_COMPLETED`, `INSTALL_ERROR`, `UPDATE_INSTALLED`, `APP_OPENED`) and alert types (`INSTALL_PERMISSION_REVOKED`, `VERSION_BELOW_MINIMUM`, `DEVICE_OFFLINE`, `EXPIRED_INVITATION_USE`). No rows deleted by the offline check; only the retention helper prunes old heartbeats.
- Dependencies added to `backend/requirements.txt`: `channels`, `daphne`, `uvicorn`, `h11`. Settings: `ASGI_APPLICATION`, in-memory `CHANNEL_LAYERS` (dev only), per-scope throttles, `OFFLINE_AFTER_HOURS=24`, `HEARTBEAT_RETENTION_DAYS=90`, `DEVICE_EVENT_MAX_BYTES=8192`, `ALERT_DEDUP_MINUTES=10`, `PUSH_BACKEND=log`, `FCM_CREDENTIALS_PATH` (path only). Dummy values are in `.env.example`.
- Device JWT endpoints: `POST /api/v1/devices/events/`, `POST /api/v1/devices/heartbeat/`, `POST /api/v1/devices/push-token/`. Devices may report only allow-listed events; `VERIFIED`/`ACTIVE` reports are rejected. Metadata allow-list, payload size cap, per-installation throttles, append-only events, server timestamps only.
- Status engine (`apps/installation_events/services.py`): download alone never means installed; first launch is inferred from `APP_OPENED` or server-side enrollment. Offline badge is set only by `check_offline_devices`, never by a device report. Distribution/dashboard/timeline endpoints now return real counts and the onboarding funnel.
- Alerts: 10-minute de-duplication, broadcast deferred with `transaction.on_commit`, live WebSocket `/ws/admin/notifications/` (admin JWT; bad token rejected with code 4401) plus polling fallback `/api/v1/admin/security/recent-alerts/`. Push abstraction logs only; `fcm` backend is a stub for the production phase.
- Admin UI: A8 stage matrix with filters and CSV export, timeline heartbeat line, Overview funnel/recent activity, global live toast with reconnect/polling; loading/empty/error states on all touched screens.
- Host app: 15-minute heartbeat worker (foreground/background only, no camera/mic/screen capture, no OS permission requests), 100-item offline queue with order-preserving flush, `APP_OPENED` report on Home (server infers `FIRST_LAUNCH`), user-initiated `INSTALL_ERROR`, FCM token skipped when unconfigured.
- Command results: `pytest -q` => 56 passed; admin `npm run lint` => clean, `npm run build` => built successfully; host-app `npx tsc -p tsconfig.json --noEmit` => exit 0. Migrations applied OK. (No host APK build by agent - see caveat.)
- Windows Task Scheduler (local/dev; no Celery/Redis on Windows): create a task running `D:\TrackingSystem\EmployeeMonitoringSystem\backend\venv\Scripts\python.exe manage.py check_offline_devices` (start in `backend`, hourly) and a daily task `manage.py prune_heartbeats`. Use the service account that can read `employee_monitoring_db`; do not store a password in the task arguments. Celery + Redis is deferred to the production/Docker phase.
- Caveats: in-memory channel layer is single-process only (WebSocket live alerts require running the ASGI server via `manage.py runserver`/Daphne; polling fallback works under any worker). Host-app `npm run build`/`assembleDebug` cannot be run by the agent because Windows Application Control blocks the Rolldown native binding; user must build with `scripts\rebuild-host-debug.ps1` (with `CAP_DEV=1` for debug only). Production re-enrol of ACTIVE employees remains an explicit audited admin action (Phase 7).


## Phase 4 Stabilization (2026-11-30, branch `phase-4-stabilize`)
- Base: `git checkout phase-4 && git pull && git checkout -b phase-4-stabilize`. No merge to `main`. Commits: `30625ee` (WebSocket/Daphne), `8c24cf1` (startup guard), `9267b04` (four-tab Home), `7f4792a` (admin polish).
- Backend: `daphne` is now first in `INSTALLED_APPS`, so `python manage.py runserver` starts the ASGI server and serves `/ws/admin/notifications/` (previously 404 under WSGI). HTTP API still served via the same `ProtocolTypeRouter`; `daphne==4.2.1` is in `backend/requirements.txt`, in-memory channel layer retained for dev.
- WebSocket auth: preferred flow is `ws://.../ws/admin/notifications/?auth=first` then first frame `{"type":"auth","token":"<admin JWT>"}`; the admin hook no longer puts the JWT in the URL. Missing credentials are rejected (close `4401`); explicit bad `?token=` is rejected; our code never logs a token. Legacy `?token=` still works for older clients but dev-server access logs will show the query string; production must use first-message auth or a header, never a query token.
- Tests added: bad/missing/valid token, first-message auth + `SecurityAlert` broadcast with a token-leak assertion, ASGI HTTP health check, and device-status field safety. `pytest -q` => 59 passed.
- `runserver` smoke (127.0.0.1:8011, `--noreload`): `GET /api/v1/health/` => 200; raw WebSocket to `/ws/admin/notifications/?auth=first` => CONNECT and `{"type":"auth_required"}`; server log shows the path without any token (no 404).
- Host app: `SplashScreen.hide()` runs in `finally` after first render; 8-second startup timeout; persisted-state routing (Invite / Awaiting approval / Home / Access revoked); error screen shows the real message with Retry and Re-enrol (clears only this app's Preferences). `DEBUG`-only `[startup]` logs include step/result/elapsed ms.
- Home shell: four tabs with bottom navigation (Home, Privacy & Data, Updates, Help/About). Heartbeat worker, offline queue, `APP_OPENED`, `Sync now` and user-reported `INSTALL_ERROR` are unchanged in behaviour. Privacy/Updates/Help show only real device-reported fields, real build info, and explicit empty states; no invented data.
- Admin polish: redeemed/revoked invitations show their real timestamps and why regeneration is disabled; timeline shows `Enrollment failed: <reason>` only from existing event metadata (no reason => "(no reason reported)"). Overview guards missing `recent_activity`; Distribution renders `last_heartbeat_at=null` as "Never" (no invalid Date parse/console error) and adds a real no-heartbeat count note.
- Verification commands and results are in the final report. Manual checks still required with a user-built APK: startup splash/error paths, Home tabs, Sync now, force-stop/reopen routing, airplane-mode Offline, revoke -> Access revoked, and admin live toast with `?auth=first` and no 404 in the runserver log. Admin browser console check on Overview/Distribution with a no-heartbeat device is a manual step; code paths are null-safe and lint/build pass.


## Phase 6 - In-app updates (2026-11-30, branch `phase-6`)
- Base: `phase-4-stabilize` at `cbf3993` (user-confirmed; local `main` is still only `phase 1`). The two generated Capacitor splash-screen registrations in `host-app/android/app/capacitor.build.gradle` and `capacitor.settings.gradle` are included here. No merge to `main`.
- Backend PART 1: `GET/POST /api/v1/app/updates/check|download/` are device-JWT only and require matching `X-App-Version-Code` + `X-App-Package`. A non-`ACTIVE` assignment gets `403` before any URL/metadata is disclosed. `POST /download/` re-authorises, appends `DOWNLOAD_AUTHORIZED` (`source: in_app_update`), and returns a 300-second URL for the native installer; `GET` keeps the browser redirect with `no-store`/`no-referrer`.
- Optional Ed25519 metadata signing: `UPDATE_SIGNING_PRIVATE_KEY` is a **path** to a PEM outside the repo; `manage.py generate_update_signing_key --output <path>` refuses repo paths/overwrites and prints only the public key. Any failure returns generic `signing-unavailable`; no key path or contents are logged.
- Admin PART 2: Releases shows real per-channel adoption from `GET /api/v1/admin/updates/status/` (installed/pending/downloaded/failed/update-due) and an audited `POST /admin/releases/<id>/update_policy/` for mandatory/minimum-version. Distribution joins the same endpoint by `assignment_id` and shows a real update badge plus CSV column. All affected screens keep loading/empty/error states; read-only roles see disabled controls.
- Host PART 3: `AppUpdatePlugin.java` stages only HTTPS (dev localhost HTTP allowed) downloads in the app cache, enforces 200 MB, verifies SHA-256, then opens the visible Android installer via `FileProvider`/`ACTION_VIEW`. No `PackageInstaller` or silent-install API is used. Android 8+ missing install permission opens Settings and requires a second explicit tap. Debug builds are labelled `Kavach DEV ONLY` with `-dev-only` version suffix. The Updates tab now checks the real endpoint, shows signature status, and opens an explicit dialog with release notes, checksum and **Download & install**.
- App build variables to set when building locally: `VITE_APP_VERSION_CODE` (integer release code) and `VITE_APP_PACKAGE_ID`. API base remains `VITE_API_BASE_URL` (emulator: `http://10.0.2.2:8000/api/v1`).
- Verification: `pytest -q` => **72 passed, 27 warnings** (12 new Phase 6 tests); `manage.py check` => 0 issues; admin `npm run lint`/`npm run build` => clean; host `npx tsc -p tsconfig.json --noEmit` and `npm run lint` => exit 0. Full endpoint contract is in `docs/api/phase6-endpoints.md`.
- Manual checks still required from the user-built APK (`scripts\rebuild-host-debug.ps1`): verify launcher label `Kavach DEV ONLY`; Updates tab shows real check result; update dialog appears and **Download & install** opens the Android installer confirmation; wrong SHA-256 never opens the installer; revoking the assignment blocks the update URL with 403; admin Releases/Distribution show real adoption badges. The assistant does not run the web/APK build because Windows Application Control blocks the Rolldown native binding.
- No Redis/Celery/Docker/real FCM/S3 credentials used; in-memory Channels and Task Scheduler remain the dev setup.


## Phase 5 - Work monitoring and privacy (2026-11-30, branch `phase-5`)
- Base: `phase-6` at `5e6beb0`; created `phase-5` from it and never merged to `main`.
- Backend PART 1: new `monitoring` app with server-controlled `ApprovedWorkApp` allow-list, per-installation `MonitoringState` (consent/pause), daily `ForegroundUsage` and employee `DataRequest`. Endpoints: device `monitoring/config|pause|usage`, `privacy/requests`; admin `monitoring/summary`, `monitoring/approved-apps`, `privacy/requests[/<id>/decision|complete]`, `privacy/retention`. Consent must be exactly `device_status,app_version,approved_work_apps`; invalid scopes are rejected. `PATCH`/`DELETE` allow-list and request decisions/completions are `SUPER_ADMIN`/`ORG_ADMIN` only and audited.
- Privacy controls: BYOD-only employee pause (1–1440 min) writes installation events + audit rows and blocks heartbeats/usage server-side; company devices get `403`. Deleting data removes only `Heartbeat` and `ForegroundUsage`; `AuditLog`, `InstallationEvent` and request records are append-only. Export returns real category JSON. Retention uses `MONITORING_RETENTION_DAYS` and `manage.py prune_monitoring_data` (with `--dry-run`).
- Admin PART 2: real Monitoring page (adoption cards, allow-list management with disabled read-only controls, per-device consent/pause/version/battery/network/foreground table) and real Privacy & data page (retention policy, request decisions, JSON export download, explicit delete confirmation). Routes `/monitoring`, `/privacy`, `/retention` now open working pages with loading/empty/error states.
- Host PART 3: `MonitoringPlugin.java` reports battery %, network type, device model/OS and **daily foreground seconds only for server-approved packages**; usage access is opt-in via Android Settings and nothing is sent when it is not granted. No camera/mic/screen capture, personal app names, messages, contacts, keystrokes or locations. Privacy tab is now a real server-backed panel with consent version, collection/forbidden lists, BYOD pause, approved-app sync, and export/delete requests. Heartbeat uses the real build version code and native diagnostics, and stops while paused.
- Demo seed: `manage.py seed_demo` is DEBUG-only; `manage.py seed_demo --reset` removes only EMP-100x demo rows, `demo/` releases and seed-marked audit entries. It now creates realistic releases, heartbeats, alerts, consent, a paused BYOD device and work-app usage. `.env.example` documents `MONITORING_*` values (dummy/defaults only; no secrets).
- Verification: `pytest tests/test_phase5.py -q` => 12 passed; full `pytest -q` => **84 passed, 27 warnings**; `manage.py check` => 0 issues; admin `npm run lint` clean and `npm run build` PASS; host `npx tsc -p tsconfig.json --noEmit` and `npm run lint` exit 0. Migrations `installation_events.0004` and `monitoring.0001` applied. Contract in `docs/api/phase5-endpoints.md`.
- Manual checks from the user-built APK (`scripts\rebuild-host-debug.ps1`): Privacy tab loads live config; BYOD pause blocks a heartbeat; granting usage access then syncing records only approved app time; export request produces JSON after admin approval; delete request removes samples but leaves audit history; admin Monitoring/Privacy pages show real demo data. No web/APK build or Gradle run by the assistant.


## Phase 7 - MDM provider boundary (2026-11-30, branch `phase-7`)
- Base: `phase-5` at `ddcbd0f`; new branch `phase-7` created from it, no merge to `main`.
- Backend PART 1: new `apps/mdm` with `MdmProvider` interface, `MockMdmProvider` (in-memory, no real action), `AmapiStubProvider` (real vendor code waits for Google Cloud/AMAPI choice and credentials) and fail-closed provider factory. `MDM_PROVIDER=mock` by default; `MDM_MOCK_FAIL_COMMANDS` exercises the failure/audit path. Migrations `mdm.0001` and `installation_events.0005` applied.
- Destructive commands require `SUPER_ADMIN`/`ORG_ADMIN`, `confirm=true`, typed `confirmation_text`, and a reason of ≥8 chars. BYOD devices get no LOCK/WIPE/RESET at all (403); company devices must be ACTIVE and verified. Each command writes append-only `MdmCommand`, `MDM_COMMAND_ISSUED` audit/event rows in one transaction; provider failure writes `MDM_COMMAND_FAILED` and returns 502 with no command row.
- Admin PART 2: `/mdm` lists real installations with provider state and available actions, opens a typed confirmation dialog for each destructive action and shows append-only command history. `/integrations` now shows the explicit MOCK vs REAL table with the exact external accounts/keys still needed; read-only roles see disabled controls.
- Host PART 3: `GET /devices/status/` adds only `device_management` scope text (BYOD work-scope vs company-managed MOCK provider). Help/About displays it; no OS setting or permission is changed by the host app.
- Verification: `pytest tests/test_phase7.py -q` => 11 passed; full `pytest -q` => **95 passed, 27 warnings**; `manage.py check` => 0 issues; admin `npm run lint` clean and `npm run build` PASS; host `npx tsc -p tsconfig.json --noEmit` and `npm run lint` exit 0. Contract in `docs/api/phase7-endpoints.md`.
- Manual checks: admin `/mdm` shows `MOCK provider`, BYOD buttons absent/blocked, typing `WIPE` enables the button, issued command appears in history; `MDM_PROVIDER=amapi` returns 502 with the vendor-choice message; Help/About shows management scope. No real AMAPI/Google Cloud call was made and no credential was read from disk.


## Phase 8 - Remote assist (2026-12-01, branch `phase-8`)
- Base: `phase-7` at `016f6bd`; new branch `phase-8` created from it, no merge to `main`.
- Backend PART 1: new `apps/remote_assist` with `RemoteAssistProvider`, in-memory `MockSignaling` and a fail-closed `LiveKitStubProvider`. Sessions are requested explicitly by SUPER_ADMIN/ORG_ADMIN/SUPPORT_AGENT, require fresh employee `VIEW_ONLY` consent, and are time-limited (`REMOTE_ASSIST_MAX_MINUTES`, clamped 1–60). CONTROL must be requested explicitly and requires `accessibility_consent` plus device-attested `accessibility_enabled`. `record`/`recording` is always rejected; no recording flag or capture path exists. Migrations `remote_assist.0001` and `installation_events.0006` applied.
- Every request/consent/decline/start/stop/failure writes append-only `AssistEvent`, `InstallationEvent` and audit rows in one transaction. Device JWT principals are never used as `AuditLog.actor`; device actions are recorded in metadata. Expired requests are hidden and marked EXPIRED. LiveKit stub failures return 502 and leave no active session.
- Admin PART 2: `/remote-assist` replaces the placeholder with a real provider banner, request form, live session table, append-only event timeline, role-aware controls and admin Stop. `/integrations` now reads live remote-assist provider status; its MOCK vs REAL table names LIVEKIT_URL/API_KEY/API_SECRET as still needed.
- Host PART 3: new Assist tab and sticky active-session banner with an always-visible Stop. `RemoteAssistPlugin.java` opens Android accessibility settings, checks whether the employee enabled `KavachAssistAccessibilityService`, and shows a persistent notification indicator (Android 13+ asks for notification permission). The accessibility service config uses `canRetrieveWindowContent=false` and its event callback is empty. Web fallback opens no media and reports accessibility unavailable.
- Demo seed: DEBUG-only `manage.py seed_demo` now also creates a stopped VIEW_ONLY session with full event trail, a pending request and a MOCK LOCK command with audit history; `--reset` removes only demo-owned rows. `.env.example` documents blank LIVEKIT_* values and remote-assist settings; no secret is stored in the repo.
- Verification: `pytest tests/test_phase8.py -q` => 11 passed; full `pytest -q` => **106 passed, 27 warnings**; `manage.py check` => 0 issues; admin `npm run lint` and `npm run build` PASS; host `npx tsc -p tsconfig.json --noEmit` and `npm run lint` exit 0. Contract in `docs/api/phase8-endpoints.md`.
- Manual checks after the user rebuilds the debug APK: admin `/remote-assist` shows `MOCK provider`, requesting a session leaves it REQUESTED, the device Assist tab declines/approves with fresh consent, CONTROL is blocked until Kavach Assist is enabled in Android Settings, the sticky banner and notification appear while active, and both employee and admin Stop work. No real LiveKit call was made and no host web/Gradle build was run by the assistant.


## Phase 9 - Hardening and pilot (2026-12-01, branch `phase-9`)
- Base: `phase-8` at `2d19384`; new branch `phase-9` created from it, no merge to `main` and no tag.
- Backend PART 1: added `apps/pilot` with `/admin/pilot/readiness/`, `/admin/pilot/roles/` and audited `POST /admin/pilot/assignments/<id>/reenrol/`. Readiness returns only booleans/counts/version strings; tests assert no secret, push token or invitation token is exposed. Re-enrol is SUPER_ADMIN-only with reason + typed `RE-ENROL`; it revokes active/verified installations and unused invitations, clears push tokens, stops active assist sessions, resets the assignment to PENDING with approval required, issues a one-time 72-hour invitation, and appends audit/event rows in one transaction. No row is deleted and employee status is unchanged.
- Added fail-closed deploy checks (`manage.py check --deploy`) for DEBUG=False: secret, hosts, CORS, DB password, HTTPS/HSTS/cookies, base URLs, stub providers and untested storage. Production-only secure settings default on when `DJANGO_DEBUG=False`; local dev behaviour is unchanged. Migration `installation_events.0007` added the re-enrol event types.
- Audit CSV export: `/admin/audit-logs/export/` is AUDITOR/admin-only, limited to 10k rows, no-store, CSV-injection-safe and appends its own `AUDIT_EXPORTED` row.
- Admin PART 2: replaced every placeholder route with real backend-backed pages: `/devices` (search, pagination, re-enrol dialog), `/roles` (real counts/boundaries), `/policies` (server policy values), `/pilot-readiness` (live checks, policies, external dependencies, phase checklist). `/audit-logs` now exports CSV. Sidebar includes Pilot readiness and Integrations; no dead sidebar link remains.
- Host PART 3: replaced the enrollment privacy notice placeholder with a structured, versioned notice (`VITE_MONITORING_NOTICE_VERSION`, default `1.0`) and submits the same version as `policy_version`. Help/About shows the notice version. No capture permission or hidden path was added.
- Verification: `pytest tests/test_phase9.py -q` => 8 passed; full `pytest -q` => **114 passed, 29 warnings**; `manage.py check` => 0 issues; `check --deploy` locally => 5 expected Django DEBUG warnings and no custom `pilot.E*`; admin `npm run lint`/`npm run build` PASS; host `npx tsc -p tsconfig.json --noEmit` and `npm run lint` PASS. Contract in `docs/api/phase9-endpoints.md`.
- Final deliverables: `docs/setup/RUNBOOK.md`, `docs/setup/EMULATOR_CHECKLIST.md` and `docs/setup/MOCK_VS_REAL.md` were added with commands, phase-grouped manual checks, exact external accounts/keys still needed, branch logs and review/merge commands. No secret was read or committed; no APK/Gradle build was run by the assistant.


