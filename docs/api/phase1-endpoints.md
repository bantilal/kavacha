# Phase 1 API Endpoints

Base: `http://127.0.0.1:8000/api/v1`
Auth: `Authorization: Bearer <access_token>` (except login/refresh/health).

## Auth
| Method | Path | Auth | Role | Notes |
|---|---|---:|---|---|
| POST | `/auth/login/` | No | Any | `{email,password}` -> `{access,refresh,user}`. Throttled 5/min. Generic 401 on failure. Audits LOGIN_SUCCESS/LOGIN_FAILED. |
| POST | `/auth/refresh/` | No | Any | `{refresh}` -> rotated access/refresh (blacklist enabled). |
| POST | `/auth/logout/` | Yes | Any | `{refresh}` blacklists refresh token. |
| GET | `/auth/me/` | Yes | Any | Current user profile. |

## Admin - Dashboard
| Method | Path | Auth | Role | Notes |
|---|---|---:|---|---|
| GET | `/admin/dashboard/summary/` | Yes | SUPER_ADMIN, ORG_ADMIN, SUPPORT_AGENT(read) | Counts: total/active/invited employees, pending approval, alerts. |

## Admin - Employees
| Method | Path | Auth | Role | Notes |
|---|---|---:|---|---|
| GET | `/admin/employees/` | Yes | Admin read/write, Support read | Paginated. `search`, `status`, `team`, `ordering`, `page`, `page_size`. |
| POST | `/admin/employees/` | Yes | SUPER_ADMIN, ORG_ADMIN | Creates employee. Audit EMPLOYEE_CREATED. |
| GET | `/admin/employees/{id}/` | Yes | Admin/Support read | Detail. |
| PATCH | `/admin/employees/{id}/` | Yes | SUPER_ADMIN, ORG_ADMIN | Updates. Audit EMPLOYEE_UPDATED. |
| POST | `/admin/employees/{id}/suspend/` | Yes | SUPER_ADMIN, ORG_ADMIN | Soft suspend. Audit EMPLOYEE_SUSPENDED. |
| POST | `/admin/employees/{id}/activate/` | Yes | SUPER_ADMIN, ORG_ADMIN | Activate. Audit EMPLOYEE_ACTIVATED. |
| DELETE | `/admin/employees/{id}/` | Yes | - | 405; hard delete not allowed. |

## Admin - Device Assignments
| Method | Path | Auth | Role | Notes |
|---|---|---:|---|---|
| GET | `/admin/device-assignments/` | Yes | Admin/Support read | Paginated. Filters: `status`, `ownership_type`, `employee`, `search`. |
| POST | `/admin/device-assignments/` | Yes | SUPER_ADMIN, ORG_ADMIN | Create assignment. Audit DEVICE_ASSIGNMENT_CREATED. |
| GET | `/admin/device-assignments/{id}/` | Yes | Admin/Support read | Detail. |
| PATCH | `/admin/device-assignments/{id}/` | Yes | SUPER_ADMIN, ORG_ADMIN | Update. Audit DEVICE_ASSIGNMENT_UPDATED. |
| GET | `/admin/device-assignments/{id}/status/` | Yes | Admin/Support read | Compact status payload. |
| POST | `/admin/device-assignments/{id}/revoke/` | Yes | SUPER_ADMIN, ORG_ADMIN | Revoke. Audit DEVICE_ASSIGNMENT_REVOKED. |

## Admin - Audit Logs
| Method | Path | Auth | Role | Notes |
|---|---|---:|---|---|
| GET | `/admin/audit-logs/` | Yes | SUPER_ADMIN, ORG_ADMIN, AUDITOR | Read-only. Filters: `actor`, `action`, `object_type`, `date_from`, `date_to`, `search`. |
| GET | `/admin/audit-logs/{id}/` | Yes | SUPER_ADMIN, ORG_ADMIN, AUDITOR | Detail. No create/update/delete API. |

## Security notes
- Custom user: `accounts.User`, email login, roles `SUPER_ADMIN|ORG_ADMIN|SUPPORT_AGENT|AUDITOR`.
- AuditLog is append-only: model save/delete blocked; Django admin has no add/change/delete.
- JWT access 15 min, refresh 7 days, rotation + blacklist.
- CORS allowed origins: `http://localhost:5173`, `http://127.0.0.1:5173`.
