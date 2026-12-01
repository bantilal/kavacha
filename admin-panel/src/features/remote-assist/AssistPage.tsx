import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import { useAuth } from '../../app/auth';
import type { AssistEventRow, AssistProviderInfo, AssistSessionRow, MdmDeviceRow } from '../../types';

const fmt = (v?: string | null) => v ? new Date(v).toLocaleString() : '—';
const statusBadge = (status: AssistSessionRow['status']) =>
  status === 'ACTIVE' ? 'badge-active' : status === 'REQUESTED' ? 'badge-pending' : 'badge-suspended';

interface SessionsResponse {
  provider: AssistProviderInfo;
  max_minutes: number;
  consent_version: string;
  results: AssistSessionRow[];
}
interface DevicesResponse { results: MdmDeviceRow[] }
interface EventsResponse { session_id: string; results: AssistEventRow[] }

export default function AssistPage() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const canManage = user?.role === 'SUPER_ADMIN' || user?.role === 'ORG_ADMIN' || user?.role === 'SUPPORT_AGENT';
  const [installationId, setInstallationId] = useState('');
  const [mode, setMode] = useState<'VIEW_ONLY' | 'CONTROL'>('VIEW_ONLY');
  const [reason, setReason] = useState('');
  const [duration, setDuration] = useState(15);
  const [formError, setFormError] = useState('');
  const [expanded, setExpanded] = useState<string | null>(null);

  const sessionsQ = useQuery({
    queryKey: ['assist-sessions'],
    queryFn: async () => (await api.get<SessionsResponse>('/admin/remote-assist/sessions/')).data,
    refetchInterval: 5000,
  });
  const devicesQ = useQuery({
    queryKey: ['assist-devices'],
    queryFn: async () => (await api.get<DevicesResponse>('/admin/mdm/devices/')).data,
  });
  const eventsQ = useQuery({
    queryKey: ['assist-events', expanded],
    enabled: Boolean(expanded),
    queryFn: async () => (await api.get<EventsResponse>(`/admin/remote-assist/sessions/${expanded}/events/`)).data,
  });

  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ['assist-sessions'] });
    void qc.invalidateQueries({ queryKey: ['assist-events', expanded] });
  };

  const request = useMutation({
    mutationFn: async () => {
      setFormError('');
      return api.post('/admin/remote-assist/sessions/', { installation_id: installationId, mode, reason, duration_minutes: duration });
    },
    onSuccess: () => { setReason(''); setMode('VIEW_ONLY'); refresh(); },
    onError: (e: unknown) => setFormError(String((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || (e as Error).message)),
  });

  const stop = useMutation({
    mutationFn: async (id: string) => api.post(`/admin/remote-assist/sessions/${id}/stop/`, { reason: 'Stopped from admin portal' }),
    onSuccess: refresh,
    onError: (e: unknown) => setFormError(String((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || (e as Error).message)),
  });

  const provider = sessionsQ.data?.provider;
  const devices = devicesQ.data?.results || [];

  return <div className="page">
    <h1 className="page-title">Remote assist</h1>
    <p className="page-sub">Support sessions start only after a fresh employee consent. VIEW_ONLY is the default; CONTROL additionally requires the employee to enable the Android accessibility service. Recording, silent access and hidden capture are not implemented.</p>

    {provider && <div className={`banner ${provider.real_media ? 'banner-warn' : 'banner-ok'}`} role="status">
      Signaling provider: <strong>{provider.label}</strong> — {provider.note}
    </div>}
    {sessionsQ.isLoading && <div className="card" style={{ padding: 24, marginTop: 12 }}>Loading sessions…</div>}
    {sessionsQ.error && <div className="card" style={{ padding: 24, marginTop: 12, color: 'var(--danger)' }}>
      Failed to load sessions. <button className="btn" onClick={refresh}>Retry</button>
    </div>}
    {formError && <div className="banner banner-warn" role="alert" style={{ marginTop: 12 }}>{formError}</div>}

    {sessionsQ.data && <>
      <div className="card" style={{ marginTop: 12, padding: 16 }}>
        <strong>Request assistance</strong>
        <p className="muted" style={{ fontSize: 12 }}>The employee sees this request on their device and must approve it again for every new session.</p>
        <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
          <select className="input" aria-label="Device" value={installationId} onChange={e => setInstallationId(e.target.value)} disabled={!canManage || request.isPending}>
            <option value="">Select a device…</option>
            {devices.map(d => <option key={d.installation_id} value={d.installation_id}>
              {d.employee} · {d.device_label} ({d.ownership_type})
            </option>)}
          </select>
          <select className="input" aria-label="Mode" value={mode} onChange={e => setMode(e.target.value as 'VIEW_ONLY' | 'CONTROL')} disabled={!canManage || request.isPending}>
            <option value="VIEW_ONLY">VIEW_ONLY (recommended)</option>
            <option value="CONTROL">CONTROL (needs accessibility consent)</option>
          </select>
          <input className="input" aria-label="Duration in minutes" type="number" min={1} max={sessionsQ.data.max_minutes}
            value={duration} onChange={e => setDuration(Number(e.target.value))} disabled={!canManage || request.isPending} />
          <input className="input" aria-label="Reason" value={reason} minLength={8} maxLength={500}
            onChange={e => setReason(e.target.value)} placeholder="Reason (minimum 8 characters)" disabled={!canManage || request.isPending} />
          <button className="btn btn-primary" disabled={!canManage || request.isPending || !installationId || reason.trim().length < 8}
            onClick={() => request.mutate()}>{request.isPending ? 'Requesting…' : 'Request session'}</button>
        </div>
        {devicesQ.error && <p className="muted" style={{ fontSize: 12 }}>Device list unavailable; selected devices cannot be requested.</p>}
        {devices.length === 0 && !devicesQ.isLoading && <p className="muted" style={{ fontSize: 12 }}>No enrolled devices are available.</p>}
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <div style={{ padding: 12, borderBottom: '1px solid var(--line)' }}><strong>Sessions</strong></div>
        {sessionsQ.data.results.length === 0 && <div className="muted" style={{ padding: 24 }}>No remote-assist sessions have been requested.</div>}
        {sessionsQ.data.results.length > 0 && <table className="table"><thead><tr>
          <th>Employee / device</th><th>Status</th><th>Mode</th><th>Reason</th><th>Consent</th><th>Expires</th><th>Actions</th>
        </tr></thead><tbody>
          {sessionsQ.data.results.map(s => <tr key={s.id}>
            <td>{s.employee}<div className="muted" style={{ fontSize: 12 }}>{s.device_label} · {s.ownership_type}</div></td>
            <td><span className={`badge ${statusBadge(s.status)}`}>{s.status}</span></td>
            <td>{s.active_mode || s.requested_mode}</td>
            <td>{s.reason}<div className="muted" style={{ fontSize: 11 }}>{s.provider || 'provider not assigned'}</div></td>
            <td>{s.consent_at ? fmt(s.consent_at) : 'Not consented'}{s.accessibility_consent && <div className="muted" style={{ fontSize: 11 }}>Accessibility consent</div>}</td>
            <td>{fmt(s.expires_at)}</td>
            <td className="row" style={{ gap: 6 }}>
              <button className="btn" onClick={() => setExpanded(expanded === s.id ? null : s.id)}>
                {expanded === s.id ? 'Hide events' : 'Events'}
              </button>
              {s.status === 'ACTIVE' && <button className="btn btn-primary" disabled={!canManage || stop.isPending}
                onClick={() => stop.mutate(s.id)}>Stop</button>}
            </td>
          </tr>)}
        </tbody></table>}
      </div>

      {expanded && <div className="card" style={{ marginTop: 16 }}>
        <div style={{ padding: 12, borderBottom: '1px solid var(--line)' }}><strong>Append-only session events</strong></div>
        {eventsQ.isLoading && <div style={{ padding: 24 }}>Loading events…</div>}
        {eventsQ.error && <div style={{ padding: 24, color: 'var(--danger)' }}>Failed to load events.</div>}
        {eventsQ.data && eventsQ.data.results.length === 0 && <div className="muted" style={{ padding: 24 }}>No events yet.</div>}
        {eventsQ.data && eventsQ.data.results.length > 0 && <table className="table"><thead><tr><th>Event</th><th>Actor</th><th>Details</th><th>Time</th></tr></thead><tbody>
          {eventsQ.data.results.map(e => <tr key={e.id}>
            <td>{e.event_type}</td><td>{e.actor || 'employee device'}</td>
            <td className="muted" style={{ fontSize: 11 }}>{JSON.stringify(e.metadata)}</td><td>{fmt(e.created_at)}</td>
          </tr>)}
        </tbody></table>}
      </div>}
    </>}
  </div>;
}
