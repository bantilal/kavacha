# Kavach runbook (Phase 9 pilot)

Repository: `D:\TrackingSystem\EmployeeMonitoringSystem`. Backend interpreter: `backend\venv\Scripts\python.exe`. PostgreSQL binaries: `C:\Program Files\PostgreSQL\17\bin`. `main` is intentionally **not** the integration branch; review the phase chain below.

## 1. Local development

```powershell
cd D:\TrackingSystem\EmployeeMonitoringSystem\backend
$env:PATH = "C:\Program Files\PostgreSQL\17\bin;$env:PATH"
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py seed_demo
.\venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

`seed_demo` is DEBUG-only; `seed_demo --reset` removes only EMP-100x demo rows, `demo/` releases and seed-marked audit rows. It never deletes real data. Demo role passwords are printed once, never stored.

Admin portal:

```powershell
cd D:\TrackingSystem\EmployeeMonitoringSystem\admin-panel
npm run lint
npm run build
npm run dev -- --host 127.0.0.1 --port 5173
```

Host app: the assistant only runs type/lint checks. The user builds the debug APK:

```powershell
cd D:\TrackingSystem\EmployeeMonitoringSystem
.\scripts\rebuild-host-debug.ps1
```

Host checks (no `npm run build`, no Gradle by the assistant):

```powershell
cd D:\TrackingSystem\EmployeeMonitoringSystem\host-app
npx tsc -p tsconfig.json --noEmit
npm run lint
```

Debug builds set `CAP_DEV=1`, use `http://10.0.2.2:8000/api/v1` and are labelled `Kavach DEV ONLY`. Never use `CAP_DEV=1` for release/production.

## 2. Verification

```powershell
cd D:\TrackingSystem\EmployeeMonitoringSystem\backend
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe manage.py check
.\venv\Scripts\python.exe manage.py check --deploy
```

With local `DJANGO_DEBUG=True`, `check --deploy` reports Django's standard development warnings and the custom `pilot.E*` checks are skipped. For a production-like check, set the hardened values from `backend/.env.example` and `DJANGO_DEBUG=False`; there must be no custom `pilot.E*` errors. Production-like checks must never read or print the real `.env`.

| Check | Phase 9 result |
|---|---|
| `pytest tests/test_phase9.py -q` | 8 passed |
| Full `pytest -q` | 114 passed, 29 warnings |
| `manage.py check` | 0 issues |
| `manage.py check --deploy` (local DEBUG) | 5 expected Django dev warnings; no custom `pilot.E*` |
| Admin `npm run lint` / `npm run build` | PASS |
| Host `npx tsc -p tsconfig.json --noEmit` / `npm run lint` | PASS |

## 3. Local scheduled maintenance (Windows Task Scheduler, dev)

Create two tasks using the same service account that can read `employee_monitoring_db`; do not put a password in task arguments.

- Hourly: start in `D:\TrackingSystem\EmployeeMonitoringSystem\backend`, run `venv\Scripts\python.exe manage.py check_offline_devices`.
- Daily: start in the same folder, run `venv\Scripts\python.exe manage.py prune_heartbeats`.
- Phase 5 sample retention: `manage.py prune_monitoring_data --dry-run` first, then without `--dry-run`.

Redis/Celery/Docker are **not** installed locally. In-memory Channels are single-process only; the admin portal has polling fallback. Production must use Redis and multiple workers only after a load test.

## 4. Production deployment gate

1. Create real `backend/.env` from `backend/.env.example`; fill values in the secret manager, never in git.
2. Set `DJANGO_DEBUG=False`, explicit `DJANGO_ALLOWED_HOSTS`, HTTPS-only `CORS_ALLOWED_ORIGINS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `SITE_BASE_URL` and `FRONTEND_BASE_URL`.
3. Keep `DEV_SHOW_OTP=False`, `MDM_PROVIDER=mock`, `REMOTE_ASSIST_PROVIDER=mock`, `PUSH_BACKEND=log`, `STORAGE_BACKEND=local` until each real provider is implemented and reviewed.
4. Run `manage.py check --deploy`; resolve every `pilot.E*` error. `pilot.W*` warnings require a documented exception.
5. Apply migrations, run the full test suite, then start with Daphne/ASGI so WebSocket auth works.
6. Terminate TLS at a reviewed reverse proxy; enable HSTS only for a domain that is ready for HTTPS permanently.

## 5. Backup / restore (operator action)

```powershell
# Backup (password supplied by the operator, never pasted into a script committed to git)
& "C:\Program Files\PostgreSQL\17\bin\pg_dump.exe" -Fc -h 127.0.0.1 -p 5432 -U <db_user> -f kavach-backup.dump employee_monitoring_db

# Restore into a verified empty database only
& "C:\Program Files\PostgreSQL\17\bin\pg_restore.exe" -h 127.0.0.1 -p 5432 -U <db_user> -d <restore_db> kavach-backup.dump
```

Before a pilot, take a backup and record its SHA-256 outside the repository. Restore practice must be performed on a separate database; never overwrite live pilot data without an approved incident ticket.

## 6. Pilot execution

1. Follow `docs/setup/EMULATOR_CHECKLIST.md` in phase order. Record PASS/FAIL and the build hash of the APK.
2. Watch `/pilot-readiness`, `/security`, `/monitoring`, `/audit-logs` and `/remote-assist` during the pilot.
3. For a lost/stolen device, use Devices → Re-enrol (SUPER_ADMIN only). It revokes credentials and stops assist sessions, but does not delete data or change employment status. Store the one-time invitation securely before leaving the page.
4. Export audit CSV from `/audit-logs` at the end of each pilot day; the export is itself audited.
5. Stop any active remote-assist session from the device banner or admin console before collecting the device.

## 7. Rollback

- **Configuration**: restore the previous reviewed `.env` values outside git and re-run `check --deploy`.
- **Application**: deploy the previous phase branch commit; migrations are additive and append-only history remains. Do not reverse append-only tables.
- **Device access**: revoke the assignment; the host then shows Access revoked. Use Re-enrol only when a fresh invitation is intended.
- **Data**: restore from the recorded backup into a separate database, verify counts, then switch traffic only with approval.

## 8. Branch state (`git log --oneline -1`)

```text
phase-6   5e6beb0 phase-6: add verified in-app updates with user-confirmed installer
phase-5   ddcbd0f phase-5: add scoped work monitoring, BYOD pause and real privacy requests
phase-7   016f6bd phase-7: add provider-first MDM with confirmed audited commands
phase-8   2d19384 phase-8: add consented MOCK remote assist with visible stop
phase-9   run `git log --oneline -1 phase-9` after the final Phase 9 commit
main      7fe021f phase 1 (intentionally not the integration base)
```

## 9. Review / merge commands (do not run until approved)

```powershell
cd D:\TrackingSystem\EmployeeMonitoringSystem
git fetch --all --prune

# Review the complete chain against the old main
git log --oneline main..origin/phase-9
git diff --stat main..origin/phase-9
git diff main..origin/phase-9 -- backend/config backend/apps admin-panel/src host-app/src docs

# After explicit approval only
git checkout main
git pull --ff-only
git merge --no-ff origin/phase-9 -m "Integrate reviewed Kavach phase 6-9 chain"
git push origin main
```

Do **not** tag a release until the user explicitly asks. No merge or tag was performed by the assistant.
