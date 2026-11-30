import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import { useAuth } from '../../app/auth';
import type { ApprovedWorkApp, MonitoringRow } from '../../types';

const fmt = (v?: string | null) => v ? new Date(v).toLocaleString() : 'Never';
const minutes = (seconds: number) => seconds ? `${(seconds / 60).toFixed(1)} min` : '0 min';

export default function MonitoringPage() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const canManage = user?.role === 'SUPER_ADMIN' || user?.role === 'ORG_ADMIN';
  const [pkg, setPkg] = useState('');
  const [label, setLabel] = useState('');
  const [error, setError] = useState('');

  const summaryQ = useQuery({ queryKey: ['monitoring-summary'], queryFn: async () => (await api.get<{ results: MonitoringRow[] }>('/admin/monitoring/summary/')).data });
  const appsQ = useQuery({ queryKey: ['approved-apps'], queryFn: async () => (await api.get<{ results: ApprovedWorkApp[] }>('/admin/monitoring/approved-apps/')).data });
  const addM = useMutation({
    mutationFn: async () => {
      setError('');
      if (!pkg.trim() || !label.trim()) throw new Error('Package and label are required.');
      await api.post('/admin/monitoring/approved-apps/', { package_name: pkg.trim(), label: label.trim() });
    },
    onSuccess: () => { setPkg(''); setLabel(''); qc.invalidateQueries({ queryKey: ['approved-apps'] }); },
    onError: (e: unknown) => setError(String((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || (e as Error).message)),
  });
  const toggleM = useMutation({
    mutationFn: async (app: ApprovedWorkApp) => api.patch(`/admin/monitoring/approved-apps/${app.id}/`, { is_active: !app.is_active }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['approved-apps'] }),
  });
  const rows = summaryQ.data?.results || [];

  return <div className="page">
    <h1 className="page-title">Monitoring</h1>
    <p className="page-sub">Work-scope only: device status, app version, battery, network type and daily foreground time for approved work apps. No messages, personal apps, photos, contacts, keystrokes or locations.</p>
    <div className="grid4" style={{ marginBottom: 16 }}>
      {[
        ['Installations', rows.length],
        ['Monitoring active', rows.filter(r => r.consent_active && !r.paused).length],
        ['Paused by employee', rows.filter(r => r.paused).length],
        ['Consent missing', rows.filter(r => !r.consent_active).length],
      ].map(([l, v]) => <div key={String(l)} className="card" style={{ padding: 16 }}><div className="muted" style={{ fontSize: 12 }}>{l}</div><div style={{ fontSize: 24, fontWeight: 700 }}>{v}</div></div>)}
    </div>

    <div className="card" style={{ padding: 16, marginBottom: 16 }}>
      <h3 style={{ marginTop: 0 }}>Approved work apps</h3>
      <p className="muted" style={{ fontSize: 12 }}>Devices can only report foreground time for packages on this server-controlled allow-list.</p>
      {!canManage && <p className="muted">Read-only role: allow-list changes are disabled.</p>}
      <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
        <input className="input" style={{ maxWidth: 260 }} placeholder="com.example.work.crm" value={pkg} disabled={!canManage} onChange={e => setPkg(e.target.value)} />
        <input className="input" style={{ maxWidth: 180 }} placeholder="Display label" value={label} disabled={!canManage} onChange={e => setLabel(e.target.value)} />
        <button className="btn btn-primary" disabled={!canManage || addM.isPending} onClick={() => addM.mutate()}>{addM.isPending ? 'Adding…' : 'Add app'}</button>
      </div>
      {error && <div className="banner banner-warn" role="alert" style={{ marginTop: 10 }}>{error}</div>}
      {appsQ.isLoading && <p className="muted">Loading allow-list…</p>}
      {appsQ.error && <p style={{ color: 'var(--danger)' }}>Failed to load allow-list.</p>}
      {appsQ.data && appsQ.data.results.length === 0 && <p className="muted">No approved work apps yet. Monitoring will not report app usage until one is added.</p>}
      {appsQ.data && appsQ.data.results.length > 0 && <table className="table" style={{ marginTop: 12 }}><thead><tr><th>App</th><th>Package</th><th>Status</th><th>Action</th></tr></thead><tbody>
        {appsQ.data.results.map(a => <tr key={a.id}><td>{a.label}</td><td style={{ fontSize: 12 }}>{a.package_name}</td><td><span className={`badge ${a.is_active ? 'badge-active' : 'badge-suspended'}`}>{a.is_active ? 'Approved' : 'Disabled'}</span></td><td><button className="btn" disabled={!canManage || toggleM.isPending} onClick={() => toggleM.mutate(a)}>{a.is_active ? 'Disable' : 'Enable'}</button></td></tr>)}
      </tbody></table>}
    </div>

    <div className="card">
      <div style={{ padding: 12, borderBottom: '1px solid var(--line)' }}><strong>Device monitoring state</strong></div>
      {summaryQ.isLoading && <div style={{ padding: 24 }}>Loading…</div>}
      {summaryQ.error && <div style={{ padding: 24, color: 'var(--danger)' }}>Failed to load monitoring data. Please refresh.</div>}
      {summaryQ.data && rows.length === 0 && <div style={{ padding: 24 }} className="muted">No installations have reported yet.</div>}
      {summaryQ.data && rows.length > 0 && <table className="table"><thead><tr>
        <th>Employee</th><th>Device</th><th>Consent</th><th>Pause</th><th>App version</th><th>Battery</th><th>Network</th><th>Foreground today</th><th>Last report</th>
      </tr></thead><tbody>
        {rows.map(r => <tr key={r.installation_id}>
          <td>{r.employee}<div className="muted" style={{ fontSize: 12 }}>{r.employee_code}</div></td>
          <td>{r.device_label}<div className="muted" style={{ fontSize: 12 }}>{r.ownership_type} · {r.device_model || 'model not reported'}</div></td>
          <td><span className={`badge ${r.consent_active ? 'badge-active' : 'badge-suspended'}`}>{r.consent_active ? `v${r.consent_policy_version}` : 'Not active'}</span></td>
          <td><span className={`badge ${r.paused ? 'badge-pending' : 'badge-active'}`}>{r.paused ? `Paused until ${fmt(r.pause_until)}` : 'Active'}</span></td>
          <td>{r.app_version_code ?? 'Not reported'}</td>
          <td>{r.battery_pct == null ? 'Not reported' : `${r.battery_pct}%`}</td>
          <td>{r.network_type || 'Not reported'}</td>
          <td>{minutes(r.foreground_today_seconds)}<div className="muted" style={{ fontSize: 11 }}>{r.approved_apps_today.map(a => a.label).join(', ') || 'no approved-app usage'}</div></td>
          <td className={r.last_heartbeat_at ? '' : 'muted'}>{fmt(r.last_heartbeat_at)}</td>
        </tr>)}
      </tbody></table>}
    </div>
  </div>;
}
