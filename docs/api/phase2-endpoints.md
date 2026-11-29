# Phase 2 API Endpoints

Base: `http://127.0.0.1:8000/api/v1`
Auth: `Authorization: Bearer <access_token>` unless noted. Public endpoints are throttled (10/min/IP) and return `Cache-Control: no-store`, `Referrer-Policy: no-referrer`.

## Admin - App Releases
| Method | Path | Auth | Role | Notes |
|---|---|---:|---|---|
| GET | `/admin/releases/` | Yes | Admin/Support read, Auditor read | Paginated. Filters: `channel`, `status`, `search`, `ordering`. |
| POST | `/admin/releases/` | Yes | SUPER_ADMIN, ORG_ADMIN | Multipart upload `file`, `channel`, optional `version_name`, `release_notes`, `is_mandatory`, `minimum_supported_version`. Validates APK, computes SHA-256, stores immutable key. |
| GET | `/admin/releases/{id}/` | Yes | Read roles | Detail. |
| POST | `/admin/releases/{id}/publish/` | Yes | SUPER_ADMIN, ORG_ADMIN | Transaction: rolls back other PUBLISHED in same pkg/platform/channel; sets PUBLISHED. Audit `RELEASE_PUBLISHED`. |
| POST | `/admin/releases/{id}/rollback/` | Yes | SUPER_ADMIN, ORG_ADMIN | Sets ROLLED_BACK. Audit `RELEASE_ROLLED_BACK`. |

## Admin - Enrollment Invitations
| Method | Path | Auth | Role | Notes |
|---|---|---:|---|---|
| GET | `/admin/enrollment-invitations/` | Yes | Read roles | Paginated. Filters: `status`, `search`. |
| POST | `/admin/enrollment-invitations/` | Yes | SUPER_ADMIN, ORG_ADMIN | `{assignment, expires_in_hours:24|72|168}`. Returns raw token/link ONCE (`raw_token_once`, `invite_url`); only SHA-256 stored. |
| POST | `/admin/enrollment-invitations/{id}/regenerate/` | Yes | SUPER_ADMIN, ORG_ADMIN | New token shown once; old hash replaced. |
| POST | `/admin/enrollment-invitations/{id}/revoke/` | Yes | SUPER_ADMIN, ORG_ADMIN | Sets revoked_at. Audit/event. |

## Admin - Distribution
| Method | Path | Auth | Role | Notes |
|---|---|---:|---|---|
| GET | `/admin/distribution/` | Yes | Read roles | Basic per-assignment invited/link-opened/downloaded from events. |

## Public - Enrollment
| Method | Path | Auth | Notes |
|---|---|---:|---|
| GET | `/enrollment/invite/validate/?token=...` | No | Generic 404 for invalid/expired/revoked/unknown. On valid: `{valid, organization, employee_first_name_masked, expires_at}`. Records LINK_OPENED once. |
| POST | `/enrollment/download/authorize/` | No | `{token}`. Revalidates token, employee ACTIVE/INVITED, assignment not revoked, PUBLISHED release exists. Returns signed URL (5 min), sha256, size, version. Records DOWNLOAD_AUTHORIZED. |
| GET | `/releases/download/?key=...&expires=...&sig=...` | No | Streams APK only for valid unexpired HMAC signature. `no-store`, `no-referrer`. |

## Security notes
- Raw invitation tokens never stored/logged; SHA-256 hash only. Regenerate/revoke audited.
- InstallationEvent is append-only. AuditLog append-only.
- Signed download URLs expire (5 min) and are tamper-checked (HMAC-SHA256, constant-time compare).
- One PUBLISHED release per package/platform/channel enforced transactionally.
