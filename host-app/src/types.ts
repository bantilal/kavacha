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
  last_sync_at: string | null;
  update_available: boolean;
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
