export type Role = 'SUPER_ADMIN' | 'ORG_ADMIN' | 'SUPPORT_AGENT' | 'AUDITOR';
export interface User { id: string; email: string; username: string; first_name: string; last_name: string; role: Role; is_active: boolean; }
export interface Employee { id: string; employee_code: string; full_name: string; email: string; phone: string; team: string; status: 'INVITED'|'ACTIVE'|'SUSPENDED'; created_by_email?: string|null; created_at: string; updated_at: string; }
export interface DeviceAssignment { id: string; employee: string; employee_code: string; employee_name: string; ownership_type: 'COMPANY'|'BYOD'; device_label: string; release_channel: 'development'|'staging'|'production'; min_app_version: string; status: 'PENDING'|'ENROLLMENT_PENDING'|'ADMIN_APPROVAL_PENDING'|'ACTIVE'|'SUSPENDED'|'REVOKED'|'REJECTED'|'VERIFICATION_FAILED'; requires_admin_approval: boolean; allow_multiple_devices: boolean; created_at: string; updated_at: string; }
export interface AuditLog { id: string; actor_email?: string|null; action: string; object_type: string; object_id: string; metadata: Record<string, unknown>; ip?: string|null; created_at: string; }
export interface Paginated<T> { count: number; next: string|null; previous: string|null; results: T[]; }
export interface DashboardSummary { total_employees: number; active_employees: number; invited_employees: number; pending_approval: number; alerts: number; offline: number; funnel: Record<string, number>; recent_activity: Array<{ id: string; event_type: string; employee: string; employee_code: string; created_at: string }>; }

export interface AppRelease { id: string; version_name: string; version_code: number; package_name: string; platform: string; channel: 'development'|'staging'|'production'; sha256: string; file_size: number; signing_cert_sha256: string; release_notes: string; is_mandatory: boolean; minimum_supported_version?: number|null; status: 'DRAFT'|'PUBLISHED'|'ROLLED_BACK'; published_at?: string|null; created_at: string; }
export interface EnrollmentInvitation { id: string; assignment: string; employee_name: string; employee_code: string; assignment_label: string; token_tail: string; expires_at: string; redeemed_at?: string|null; revoked_at?: string|null; download_count: number; link_opened_at?: string|null; status: 'ACTIVE'|'USED'|'EXPIRED'|'REVOKED'; created_at: string; invite_url?: string; raw_token_once?: string; warning?: string; }
export interface DistributionRow { assignment_id: string; employee: string; employee_code: string; device_label: string; assignment_status: string; stage: string; badge: string; invited: boolean; link_opened: boolean; downloaded: boolean; installed: boolean; first_launch: boolean; awaiting_approval: boolean; active: boolean; is_offline: boolean; update_available: boolean; verification_failed: boolean; revoked: boolean; last_heartbeat_at?: string|null; installed_version_code?: number|null; device_model?: string; invitation_status?: string|null; }
export interface UpdateStatusRow { installation_id: string; assignment_id: string; employee: string; employee_code: string; device_label: string; channel: 'development'|'staging'|'production'; assignment_status: string; installed_version_code: number|null; latest_version_code: number|null; latest_version_name?: string|null; update_available: boolean; update_status: 'Up to date'|'Update available'|'Downloaded'|'Installed'|'Failed'; last_error_at?: string|null; }
export interface MonitoringRow { installation_id: string; employee: string; employee_code: string; device_label: string; ownership_type: 'COMPANY'|'BYOD'; assignment_status: string; consent_active: boolean; consent_policy_version: string; paused: boolean; pause_until?: string|null; last_heartbeat_at?: string|null; app_version_code: number|null; device_model: string; battery_pct: number|null; network_type: string; app_state: string; foreground_today_seconds: number; approved_apps_today: Array<{package_name:string;label:string;foreground_seconds:number}>; last_usage_sync_at?: string|null; }
export interface ApprovedWorkApp { id: number; package_name: string; label: string; is_active: boolean; updated_at: string; }
export interface PrivacyRequestRow { id: string; request_type: 'EXPORT'|'DELETE'; status: 'PENDING'|'APPROVED'|'REJECTED'|'COMPLETED'; reason: string; created_at: string; resolved_at?: string|null; employee: string; employee_code: string; installation_id: string; }
export interface MdmProviderInfo { name: string; label: string; real_actions: boolean; note: string; }
export interface MdmDeviceRow { installation_id: string; assignment_id: string; employee: string; employee_code: string; device_label: string; ownership_type: 'COMPANY'|'BYOD'; assignment_status: string; installed_version_code: number|null; last_seen_at?: string|null; managed: boolean; compliance: string; provider_note: string; available_actions: Array<'LOCK'|'WIPE'|'RESET'>; blocked_reason: string; }
export interface MdmCommandRow { id: string; action: 'LOCK'|'WIPE'|'RESET'; status: 'ACCEPTED'|'FAILED'; reason: string; provider: string; provider_command_id: string; requested_by: string; installation_id: string; created_at: string; }
export interface AssistProviderInfo { name: string; label: string; real_media: boolean; recording: boolean; credentials_configured?: boolean; note: string; }
export interface AssistSessionRow { id: string; installation_id: string; employee: string; employee_code: string; device_label: string; ownership_type: 'COMPANY'|'BYOD'; status: 'REQUESTED'|'DECLINED'|'ACTIVE'|'STOPPED'|'EXPIRED'|'FAILED'; requested_mode: 'VIEW_ONLY'|'CONTROL'; active_mode: ''|'VIEW_ONLY'|'CONTROL'; reason: string; duration_minutes: number; requested_by: string; consent_at?: string|null; consent_version: string; accessibility_consent: boolean; started_at?: string|null; expires_at?: string|null; stopped_at?: string|null; stop_reason: string; provider: string; provider_room: string; recording_enabled: false; created_at: string; }
export interface AssistEventRow { id: string; event_type: string; actor: string; metadata: Record<string, unknown>; created_at: string; }
export interface RetentionInfo { monitoring_retention_days: number; heartbeat_retention_days: number; usage_rows: number; heartbeat_rows: number; pending_requests: number; append_only: string[]; maintenance_commands: string[]; }
export interface PilotCheck { id: string; label: string; status: 'PASS'|'WARN'|'FAIL'; detail: string; }
export interface PilotReadiness {
  generated_by: { id: string; email: string; role: Role } | null;
  overall: 'PASS'|'WARN'|'FAIL';
  mock_pilot_ready: boolean;
  real_vendor_ready: boolean;
  checks: PilotCheck[];
  policies: Record<string, string|number|boolean>;
  providers: { mdm: MdmProviderInfo; remote_assist: AssistProviderInfo };
  external_dependencies_pending: string[];
  note: string;
}
export interface PilotRole { role: Role; label: string; can_manage: boolean; can_reenrol: boolean; description: string; user_count: number; }
export interface PilotRoles { current_user: { id: string; email: string; role: Role }; roles: PilotRole[]; total_users: number; note: string; }

export interface SecurityAlert { id: string; assignment?: string|null; assignment_label?: string|null; employee_name?: string|null; alert_type: string; severity: 'LOW'|'MEDIUM'|'HIGH'|'CRITICAL'; details: Record<string, unknown>; resolved_at?: string|null; created_at: string; }
export interface TimelineEvent { id: string; event_type: string; metadata: Record<string, unknown>; created_at: string; }
export interface TimelineResponse { events: TimelineEvent[]; badge: string; status: string; last_heartbeat: { recorded_at: string; version_code: number|null; os_version: string; device_model: string; battery_pct: number|null; network_type: string; app_state: string }|null; installed_version_code: number|null; device_model: string; }
