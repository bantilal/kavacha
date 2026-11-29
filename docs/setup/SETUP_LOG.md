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
