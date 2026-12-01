import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import { useAuth } from '../../app/auth';
import type { MdmCommandRow, MdmDeviceRow, MdmProviderInfo } from '../../types';

const fmt = (v?: string | null) => v ? new Date(v).toLocaleString() : 'Never';
const destructive: Record<string, string> = {
  LOCK: 'This locks the company device immediately. The employee must contact support to unlock it.',
  WIPE: 'This erases company data on the device. It cannot be undone.',
  RESET: 'This resets the device PIN/policy. The employee will need the new credentials.',
};

interface DevicesResponse { provider: MdmProviderInfo; results: MdmDeviceRow[] }
interface CommandsResponse { provider: MdmProviderInfo; results: MdmCommandRow[] }

export default function MdmPage() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const canManage = user?.role === 'SUPER_ADMIN' || user?.role === 'ORG_ADMIN';
  const [target, setTarget] = useState<MdmDeviceRow | null>(null);
  const [action, setAction] = useState<'LOCK' | 'WIPE' | 'RESET'>('LOCK');
  const [reason, setReason] = useState('');
  const [typed, setTyped] = useState('');
  const [error, setError] = useState('');

  const devicesQ = useQuery({ queryKey: ['mdm-devices'], queryFn: async () => (await api.get<DevicesResponse>('/admin/mdm/devices/')).data });
  const commandsQ = useQuery({ queryKey: ['mdm-commands'], queryFn: async () => (await api.get<CommandsResponse>('/admin/mdm/commands/')).data });

  const issue = useMutation({
    mutationFn: async () => {
      setError('');
      if (!target) throw new Error('No device selected.');
      const r = await api.post(`/admin/mdm/devices/${target.installation_id}/commands/`,
        { action, reason, confirm: true, confirmation_text: typed });
      return r.data;
    },
    onSuccess: () => {
      setTarget(null); setReason(''); setTyped('');
      qc.invalidateQueries({ queryKey: ['mdm-devices'] });
      qc.invalidateQueries({ queryKey: ['mdm-commands'] });
    },
    onError: (e: unknown) => setError(String((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || (e as Error).message)),
  });

  const open = (row: MdmDeviceRow, act: 'LOCK' | 'WIPE' | 'RESET') => {
    setTarget(row); setAction(act); setTyped(''); setError('');
  };

  return <div className="page">
    <h1 className="page-title">Mobile device management</h1>
    <p className="page-sub">Provider-first MDM. Destructive commands require a reason, typed confirmation, admin RBAC and an append-only audit entry. BYOD personal devices never receive wipe, full-device lock or reset.</p>

    {devicesQ.isLoading && <div className="card" style={{ padding: 24 }}>Loading devices…</div>}
    {devicesQ.error && <div className="card" style={{ padding: 24, color: 'var(--danger)' }}>Failed to load MDM devices.</div>}
    {devicesQ.data && <>
      <div className={`banner ${devicesQ.data.provider.real_actions ? 'banner-warn' : 'banner-ok'}`} role="status">
        Provider: <strong>{devicesQ.data.provider.label}</strong> — {devicesQ.data.provider.note}
      </div>
      <div className="card" style={{ marginTop: 12 }}>
        <div style={{ padding: 12, borderBottom: '1px solid var(--line)' }}><strong>Devices</strong></div>
        {devicesQ.data.results.length === 0 && <div className="muted" style={{ padding: 24 }}>No installations reported yet.</div>}
        {devicesQ.data.results.length > 0 && <table className="table"><thead><tr>
          <th>Employee</th><th>Device</th><th>Ownership</th><th>Provider state</th><th>Actions</th>
        </tr></thead><tbody>
          {devicesQ.data.results.map(d => <tr key={d.installation_id}>
            <td>{d.employee}<div className="muted" style={{ fontSize: 12 }}>{d.employee_code}</div></td>
            <td>{d.device_label}<div className="muted" style={{ fontSize: 12 }}>{d.assignment_status} · last seen {fmt(d.last_seen_at)}</div></td>
            <td><span className={`badge ${d.ownership_type === 'BYOD' ? 'badge-pending' : 'badge-active'}`}>{d.ownership_type}</span></td>
            <td>{d.compliance}<div className="muted" style={{ fontSize: 11 }}>{d.provider_note}</div></td>
            <td className="row" style={{ gap: 6 }}>
              {d.available_actions.length === 0
                ? <span className="muted" style={{ fontSize: 12 }}>{d.blocked_reason}</span>
                : d.available_actions.map(a => <button key={a} className="btn" disabled={!canManage || issue.isPending}
                    onClick={() => open(d, a)}>{a}</button>)}
            </td>
          </tr>)}
        </tbody></table>}
      </div>
    </>}

    <div className="card" style={{ marginTop: 16 }}>
      <div style={{ padding: 12, borderBottom: '1px solid var(--line)' }}><strong>Command history (append-only)</strong></div>
      {commandsQ.isLoading && <div style={{ padding: 24 }}>Loading…</div>}
      {commandsQ.error && <div style={{ padding: 24, color: 'var(--danger)' }}>Failed to load commands.</div>}
      {commandsQ.data && commandsQ.data.results.length === 0 && <div className="muted" style={{ padding: 24 }}>No MDM commands have been issued.</div>}
      {commandsQ.data && commandsQ.data.results.length > 0 && <table className="table"><thead><tr>
        <th>Action</th><th>Status</th><th>Reason</th><th>Requested by</th><th>Provider ID</th><th>Time</th>
      </tr></thead><tbody>
        {commandsQ.data.results.map(c => <tr key={c.id}>
          <td>{c.action}</td>
          <td><span className={`badge ${c.status === 'ACCEPTED' ? 'badge-active' : 'badge-suspended'}`}>{c.status}</span></td>
          <td>{c.reason}</td><td>{c.requested_by || 'system'}</td>
          <td className="muted" style={{ fontSize: 11 }}>{c.provider_command_id || '—'}</td>
          <td>{fmt(c.created_at)}</td>
        </tr>)}
      </tbody></table>}
    </div>
    {error && <div className="banner banner-warn" role="alert" style={{ marginTop: 12 }}>{error}</div>}

    {target && <div role="presentation" style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.45)', display: 'grid', placeItems: 'center', padding: 16, zIndex: 50 }}>
      <div className="card" role="dialog" aria-modal="true" style={{ width: 'min(480px,100%)', padding: 20 }}>
        <h2 style={{ marginTop: 0 }}>Confirm {action}</h2>
        <p><strong>{target.device_label}</strong> · {target.employee} · {target.ownership_type}</p>
        <div className="banner banner-warn" role="note">{destructive[action]}</div>
        {devicesQ.data && <p className="muted" style={{ fontSize: 12 }}>Provider: {devicesQ.data.provider.label} — {devicesQ.data.provider.note}</p>}
        <label className="muted" style={{ fontSize: 12, display: 'block', marginTop: 12 }}>Reason (minimum 8 characters)</label>
        <input className="input" value={reason} minLength={8} maxLength={500} onChange={e => setReason(e.target.value)} placeholder="e.g. Device reported lost by employee" />
        <label className="muted" style={{ fontSize: 12, display: 'block', marginTop: 10 }}>Type <strong>{action}</strong> to confirm</label>
        <input className="input" value={typed} onChange={e => setTyped(e.target.value)} placeholder={action} />
        <div className="row" style={{ marginTop: 16, justifyContent: 'flex-end' }}>
          <button className="btn" onClick={() => setTarget(null)} disabled={issue.isPending}>Cancel</button>
          <button className="btn btn-primary" disabled={issue.isPending || reason.trim().length < 8 || typed.trim() !== action}
            onClick={() => issue.mutate()}>{issue.isPending ? 'Issuing…' : `Issue ${action}`}</button>
        </div>
      </div>
    </div>}
  </div>;
}
