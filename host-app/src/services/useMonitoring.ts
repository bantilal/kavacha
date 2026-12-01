import { useCallback, useEffect, useState } from 'react';
import { api, describeApiError, getToken } from '../api';
import Monitoring from '../plugins/monitoring';
import type { MonitoringConfig, PrivacyRequest } from '../types';

interface UsageResult { status: 'RECORDED' | 'SKIPPED' | 'PERMISSION_REQUIRED' | 'FAILED'; detail?: string }

function authHeaders(token: string) { return { Authorization: `Bearer ${token}` }; }

function localDate(): string {
  const d = new Date();
  const pad = (v: number) => String(v).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** Real work-scope monitoring/privacy state from the server. No local guesswork. */
export function useMonitoring() {
  const [config, setConfig] = useState<MonitoringConfig | null>(null);
  const [requests, setRequests] = useState<PrivacyRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');

  const refresh = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const token = await getToken('device_access');
      const headers = authHeaders(token || '');
      const [cfg, reqs] = await Promise.all([
        api.get<MonitoringConfig>('/devices/monitoring/config/', { headers }),
        api.get<{ results: PrivacyRequest[] }>('/devices/privacy/requests/', { headers }),
      ]);
      setConfig(cfg.data);
      setRequests(reqs.data.results);
    } catch (e) {
      setError(describeApiError(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const setPaused = useCallback(async (paused: boolean, durationMinutes = 60, reason = '') => {
    setBusy(true);
    setMessage('');
    try {
      const token = await getToken('device_access');
      const r = await api.post('/devices/monitoring/pause/', { paused, duration_minutes: durationMinutes, reason }, { headers: authHeaders(token || '') });
      setConfig(prev => prev ? { ...prev, paused: Boolean(r.data.paused), pause_until: r.data.pause_until, pause_reason: r.data.reason || '', monitoring_enabled: Boolean(r.data.monitoring_enabled) } : prev);
      setMessage(paused ? 'Work monitoring paused. No further work-scope samples are sent until you resume.' : 'Work monitoring resumed.');
    } catch (e) {
      setMessage(describeApiError(e));
    } finally {
      setBusy(false);
    }
  }, []);

  const createRequest = useCallback(async (requestType: 'EXPORT' | 'DELETE', reason = '') => {
    setBusy(true);
    setMessage('');
    try {
      const token = await getToken('device_access');
      await api.post('/devices/privacy/requests/', { request_type: requestType, reason }, { headers: authHeaders(token || '') });
      setMessage('Request submitted. Your administrator must approve it before any data is exported or deleted.');
      await refresh();
    } catch (e) {
      setMessage(describeApiError(e));
    } finally {
      setBusy(false);
    }
  }, [refresh]);

  const syncWorkUsage = useCallback(async (): Promise<UsageResult> => {
    if (!config?.monitoring_enabled) return { status: 'SKIPPED', detail: config?.reason || 'Monitoring is not active.' };
    const packages = config.approved_apps.map(a => a.package_name);
    if (packages.length === 0) return { status: 'SKIPPED', detail: 'No approved work apps are configured.' };
    try {
      const result = await Monitoring.approvedUsage({ packages });
      if (!result.granted) return { status: 'PERMISSION_REQUIRED', detail: 'Grant Usage access in Android Settings, then sync again. Only approved work packages are read.' };
      const apps = Object.entries(result.usage).map(([package_name, foreground_seconds]) => ({ package_name, foreground_seconds }));
      const token = await getToken('device_access');
      const r = await api.post('/devices/monitoring/usage/', { date: localDate(), apps }, { headers: authHeaders(token || '') });
      return { status: 'RECORDED', detail: `Recorded ${String(r.data.stored)} approved app(s); ignored ${String(r.data.skipped)} unapproved entry/entries.` };
    } catch (e) {
      return { status: 'FAILED', detail: describeApiError(e) };
    }
  }, [config]);

  const openUsageSettings = useCallback(async () => {
    try { await Monitoring.openUsageAccessSettings(); }
    catch (e) { setMessage('Usage access settings are unavailable on this device.'); void e; }
  }, []);

  return { config, requests, loading, error, busy, message, refresh, setPaused, createRequest, syncWorkUsage, openUsageSettings, setMessage };
}
