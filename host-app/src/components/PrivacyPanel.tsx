import { useState } from 'react';
import type { DeviceStatus, MonitoringConfig, PrivacyRequest } from '../types';

interface Props {
  status: DeviceStatus | null;
  queue: number;
  config: MonitoringConfig | null;
  requests: PrivacyRequest[];
  loading: boolean;
  error: string;
  busy: boolean;
  message: string;
  onRefresh: () => void;
  onPause: (paused: boolean, minutes?: number, reason?: string) => void;
  onRequest: (type: 'EXPORT' | 'DELETE', reason: string) => void;
  onSyncUsage: () => Promise<{ status: string; detail?: string }>;
  onOpenUsageSettings: () => void;
  onMessage: (value: string) => void;
}

const fmt = (v?: string | null) => v ? new Date(v).toLocaleString() : 'Not reported yet';

/** Real server-backed Privacy & Data view. No hidden collection or silent permission changes. */
export default function PrivacyPanel(props: Props) {
  const { config, requests, status, queue } = props;
  const [minutes, setMinutes] = useState(60);
  const [reason, setReason] = useState('');
  const [deleteConfirm, setDeleteConfirm] = useState(false);
  const [requestReason, setRequestReason] = useState('');
  const [usageMessage, setUsageMessage] = useState('');
  const [syncing, setSyncing] = useState(false);

  const syncUsage = async () => {
    setSyncing(true);
    setUsageMessage('');
    const result = await props.onSyncUsage();
    setUsageMessage(result.detail || result.status);
    setSyncing(false);
  };

  return <div className="card">
    <h2>Privacy &amp; Data</h2>
    <p className="muted">Kavach collects only work-scope diagnostics that the server has authorised. It never hides camera, microphone or screen capture, and never bypasses Android permissions.</p>

    {props.loading && <p className="muted">Loading your privacy settings…</p>}
    {props.error && <div className="banner banner-warn" role="alert">Could not load privacy settings: {props.error}<div style={{ marginTop: 8 }}><button className="btn" onClick={props.onRefresh}>Retry</button></div></div>}

    {config && <>
      <div className={`banner ${config.monitoring_enabled ? 'banner-ok' : 'banner-warn'}`} role="status">
        Work monitoring: {config.monitoring_enabled ? 'active' : `paused or not consented — ${config.reason || 'inactive'}`}
      </div>
      <ul className="data-list">
        <li>Consent policy version: {config.consent_policy_version || 'Not recorded'} · Privacy notice: v{config.privacy_notice_version}</li>
        <li>Device ownership: {config.ownership_type} · Assignment: {config.assignment_status}</li>
        <li>Retention for work-app usage: {config.retention_days} days</li>
        <li>Last device report: {fmt(status?.last_sync_at)} · Offline queue: {queue} item(s)</li>
        <li>Device model: {status?.device_model || 'Not reported yet'} · Installed version: {status?.installed_version_name || String(status?.installed_version_code ?? 'Not reported yet')}</li>
      </ul>

      <h3 style={{ marginTop: 14 }}>Collected categories</h3>
      <p className="muted" style={{ fontSize: 12 }}>{config.collection.join(' · ')}</p>
      <h3 style={{ marginTop: 10 }}>Never collected</h3>
      <p className="muted" style={{ fontSize: 12 }}>{config.forbidden.join(' · ')}</p>

      <h3 style={{ marginTop: 14 }}>Approved work apps</h3>
      {config.approved_apps.length === 0
        ? <p className="muted">No approved work apps are configured; no app-usage time is collected.</p>
        : <ul className="data-list">{config.approved_apps.map(a => <li key={a.package_name}>{a.label} <span className="muted">({a.package_name})</span></li>)}</ul>}
      <div className="row" style={{ marginTop: 8, flexWrap: 'wrap' }}>
        <button className="btn" disabled={syncing || !config.monitoring_enabled} onClick={() => void syncUsage()}>{syncing ? 'Syncing…' : 'Sync today’s approved work-app time'}</button>
        <button className="btn" onClick={props.onOpenUsageSettings}>Open Android usage-access settings</button>
      </div>
      {usageMessage && <p className="muted" style={{ fontSize: 12 }} role="status">{usageMessage}</p>}
      <p className="muted" style={{ fontSize: 11 }}>Usage access is opt-in. Kavach reads only foreground seconds for the packages listed above; it does not send personal app names, messages, photos, contacts, keystrokes or locations.</p>

      {config.can_pause && <div style={{ marginTop: 14, borderTop: '1px solid var(--line)', paddingTop: 12 }}>
        <h3 style={{ marginTop: 0 }}>BYOD pause</h3>
        <p className="muted" style={{ fontSize: 12 }}>{config.paused ? `Paused until ${fmt(config.pause_until)}. ${config.pause_reason || ''}` : 'Pause stops all work-scope reporting until you resume or the timer ends.'}</p>
        <div className="row" style={{ flexWrap: 'wrap' }}>
          <select className="input" aria-label="Pause duration" value={minutes} onChange={e => setMinutes(Number(e.target.value))}>
            <option value={15}>15 minutes</option><option value={60}>1 hour</option><option value={240}>4 hours</option><option value={1440}>24 hours</option>
          </select>
          <input className="input" aria-label="Pause reason" placeholder="Reason (optional)" maxLength={200} value={reason} onChange={e => setReason(e.target.value)} />
          <button className="btn btn-primary" disabled={props.busy || config.paused} onClick={() => { props.onPause(true, minutes, reason); setReason(''); }}>Pause work monitoring</button>
          <button className="btn" disabled={props.busy || !config.paused} onClick={() => props.onPause(false)}>Resume</button>
        </div>
      </div>}

      <div style={{ marginTop: 14, borderTop: '1px solid var(--line)', paddingTop: 12 }}>
        <h3 style={{ marginTop: 0 }}>Your data requests</h3>
        <input className="input" aria-label="Request reason" placeholder="Reason (optional)" maxLength={500} value={requestReason} onChange={e => setRequestReason(e.target.value)} />
        <div className="row" style={{ marginTop: 8 }}>
          <button className="btn" disabled={props.busy} onClick={() => { props.onRequest('EXPORT', requestReason); setRequestReason(''); }}>Request data export</button>
          <button className="btn" disabled={props.busy} onClick={() => setDeleteConfirm(true)}>Request deletion</button>
        </div>
        {props.message && <div className="banner banner-warn" role="status" style={{ marginTop: 8 }}>{props.message}<div style={{ marginTop: 6 }}><button className="btn" onClick={() => props.onMessage('')}>Dismiss</button></div></div>}
        {requests.length === 0 ? <p className="muted" style={{ fontSize: 12 }}>No requests yet.</p> : <ul className="data-list">
          {requests.map(r => <li key={r.id}>{r.request_type} · {r.status} · {fmt(r.created_at)}</li>)}
        </ul>}
        <p className="muted" style={{ fontSize: 11 }}>Deletion removes work-monitoring samples only. Append-only audit and installation events are retained for security and legal reasons.</p>
      </div>
    </>}

    {deleteConfirm && <div role="presentation" style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.45)', display: 'grid', placeItems: 'center', padding: 16, zIndex: 50 }}>
      <div className="card" role="dialog" aria-modal="true" style={{ width: 'min(440px,100%)', padding: 20 }}>
        <h2 style={{ marginTop: 0 }}>Request deletion</h2>
        <p>You are asking your administrator to delete work-monitoring samples for this installation. This is a request; it is not performed until approved and audited.</p>
        <div className="row" style={{ justifyContent: 'flex-end' }}>
          <button className="btn" onClick={() => setDeleteConfirm(false)}>Cancel</button>
          <button className="btn btn-primary" onClick={() => { props.onRequest('DELETE', requestReason); setDeleteConfirm(false); setRequestReason(''); }}>Submit deletion request</button>
        </div>
      </div>
    </div>}
  </div>;
}
