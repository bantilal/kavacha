export type Role = 'SUPER_ADMIN' | 'ORG_ADMIN' | 'SUPPORT_AGENT' | 'AUDITOR';
export interface User { id: string; email: string; username: string; first_name: string; last_name: string; role: Role; is_active: boolean; }
export interface Employee { id: string; employee_code: string; full_name: string; email: string; phone: string; team: string; status: 'INVITED'|'ACTIVE'|'SUSPENDED'; created_by_email?: string|null; created_at: string; updated_at: string; }
export interface DeviceAssignment { id: string; employee: string; employee_code: string; employee_name: string; ownership_type: 'COMPANY'|'BYOD'; device_label: string; release_channel: 'development'|'staging'|'production'; min_app_version: string; status: 'PENDING'|'ENROLLMENT_PENDING'|'ACTIVE'|'SUSPENDED'|'REVOKED'; requires_admin_approval: boolean; allow_multiple_devices: boolean; created_at: string; updated_at: string; }
export interface AuditLog { id: string; actor_email?: string|null; action: string; object_type: string; object_id: string; metadata: Record<string, unknown>; ip?: string|null; created_at: string; }
export interface Paginated<T> { count: number; next: string|null; previous: string|null; results: T[]; }
export interface DashboardSummary { total_employees: number; active_employees: number; invited_employees: number; pending_approval: number; alerts: number; }
