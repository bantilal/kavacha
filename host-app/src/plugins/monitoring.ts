import { registerPlugin } from '@capacitor/core';

export interface MonitoringDiagnostics {
  battery_pct: number | null;
  network_type: string;
  device_model: string;
  os_version: string;
}

export interface ApprovedUsageResult {
  granted: boolean;
  /** package name -> whole seconds of foreground time since local midnight */
  usage: Record<string, number>;
}

export interface MonitoringPlugin {
  diagnostics(): Promise<MonitoringDiagnostics>;
  approvedUsage(options: { packages: string[] }): Promise<ApprovedUsageResult>;
  openUsageAccessSettings(): Promise<void>;
}

const Monitoring = registerPlugin<MonitoringPlugin>('Monitoring');
export default Monitoring;
