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
