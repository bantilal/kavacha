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
