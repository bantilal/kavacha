export interface DeviceStatus {
  assignment_status: string;
  installation_active: boolean;
  is_verified: boolean;
  is_offline: boolean;
  employee_first_name: string;
  organization: string;
  installed_version_code: number | null;
  installed_version_name: string;
  latest_version_name: string;
  device_model: string;
  device_management: string;
  last_sync_at: string | null;
  update_available: boolean;
}

export interface MonitoringConfig {
  monitoring_enabled: boolean;
  reason: string;
  ownership_type: 'COMPANY' | 'BYOD';
  assignment_status: string;
  consent_active: boolean;
  consent_policy_version: string;
  privacy_notice_version: string;
  paused: boolean;
  pause_until: string | null;
  pause_reason: string;
  can_pause: boolean;
  collection: string[];
  forbidden: string[];
  retention_days: number;
  approved_apps: Array<{ package_name: string; label: string }>;
  server_time: string;
}

export interface PrivacyRequest {
  id: string;
  request_type: 'EXPORT' | 'DELETE';
  status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'COMPLETED';
  reason: string;
  created_at: string;
  resolved_at: string | null;
}

export interface AssistProviderInfo {
  name: string;
  label: string;
  real_media: boolean;
  recording: boolean;
  credentials_configured?: boolean;
  note: string;
}

export interface PendingAssistSession {
  id: string;
  requested_mode: 'VIEW_ONLY' | 'CONTROL';
  reason: string;
  duration_minutes: number;
  expires_at: string;
  requested_by: string;
  consent_version: string;
  recording_enabled: false;
  note: string;
}

export interface ActiveAssistSession {
  id: string;
  active_mode: 'VIEW_ONLY' | 'CONTROL';
  started_at: string | null;
  expires_at: string | null;
  provider: string;
  provider_room: string;
  recording_enabled: false;
  note: string;
}

export interface AppUpdateInfo {
  update_available: boolean;
  latest_version: string | null;
  latest_version_code: number | null;
  mandatory: boolean;
  release_notes: string;
  file_size: number | null;
  sha256: string | null;
  signing_cert_sha256: string;
  download_url: string | null;
  signed_metadata: Record<string, unknown> | null;
  metadata_signature: string | null;
  metadata_signature_status: 'signed' | 'skipped-no-key' | 'signing-unavailable' | 'no-update';
}
