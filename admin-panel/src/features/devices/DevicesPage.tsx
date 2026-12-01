import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import { useAuth } from '../../app/auth';
import type { DeviceAssignment, EnrollmentInvitation, Paginated } from '../../types';

const fmt = (v?: string | null) => v ? new Date(v).toLocaleString() : '—';

export default function DevicesPage() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const isSuper = user?.role === 'SUPER_ADMIN';
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [target, setTarget] = useState<DeviceAssignment | null>(null);
  const [reason, setReason] = useState('');
  const [typed, setTyped] = useState('');
  const [error, setError] = useState('');
  const [issued, setIssued] = useState<EnrollmentInvitation | null>(null);

  const devicesQ = useQuery({
    queryKey: ['admin-devices', search, page],
    queryFn: async () => (await api.get<Paginated<DeviceAssignment>>('/admin/devices/',
      { params: { search: search || undefined, page } })).data,
  });

  const reenrol = useMutation({
    mutationFn: async () => {
      if (!target) throw new Error('No device selected.');
      setError('');
      const response = await api.post<EnrollmentInvitation>(
        `/admin/pilot/assignments/${target.id}/reenrol/`,
        { assignment: target.id, reason, confirm: true, confirmation_text: 'RE-ENROL' },
      );
      return response.data;
    },
    onSuccess: (result) => {
      setIssued(result);
      setTarget(null);
      setReason('');
      setTyped('');
      void qc.invalidateQueries({ queryKey: ['admin-devices'] });
    },
    onError: (e: unknown) => setError(String((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || (e as Error).message)),
  });

  return <div className="page">
    <h1 className="page-title">Devices</h1>
    <p className="page-sub">Real device assignments and enrollment stage. Re-enrol revokes existing device credentials, stops active support sessions and issues a fresh single-use invitation; it never deletes history or changes employment status.</p>

    {issued && <div className="banner banner-warn" role="status" style={{ marginBottom: 12 }}>
      <strong>Credentials revoked. New invitation:</strong>
      <div style={{ wordBreak: 'break-all', marginTop: 4 }}>{issued.raw_token_once}</div>
      <div className="muted" style={{ fontSize: 12 }}>{issued.warning}</div>
      <div className="row" style={{ marginTop: 8 }}>
        <button className="btn" onClick={() => { void navigator.clipboard?.writeText(issued.raw_token_once || ''); }}>Copy once</button>
        <button className="btn" onClick={() => setIssued(null)}>Done</button>
      </div>
    </div>}
    {error && <div className="banner banner-warn" role="alert" style={{ marginBottom: 12 }}>{error}</div>}

    <div className="card" style={{ padding: 16, marginBottom: 12 }}>
      <input className="input" aria-label="Search devices" placeholder="Search employee, code or device label…"
        value={search} onChange={e => { setSearch(e.target.value); setPage(1); }} />
    </div>

    <div className="card">
      {devicesQ.isLoading && <div style={{ padding: 24 }}>Loading devices…</div>}
      {devicesQ.error && <div style={{ padding: 24, color: 'var(--danger)' }}>Failed to load devices. You may not have permission.</div>}
      {devicesQ.data && devicesQ.data.results.length === 0 && <div className="muted" style={{ padding: 24 }}>No device assignments match this filter.</div>}
      {devicesQ.data && devicesQ.data.results.length > 0 && <table className="table"><thead><tr>
        <th>Employee</th><th>Device</th><th>Ownership</th><th>Status</th><th>Approval</th><th>Created</th><th>Actions</th>
      </tr></thead><tbody>
        {devicesQ.data.results.map(d => <tr key={d.id}>
          <td>{d.employee_name}<div className="muted" style={{ fontSize: 12 }}>{d.employee_code}</div></td>
          <td>{d.device_label}<div className="muted" style={{ fontSize: 11 }}>{d.release_channel}</div></td>
          <td><span className={`badge ${d.ownership_type === 'BYOD' ? 'badge-pending' : 'badge-active'}`}>{d.ownership_type}</span></td>
          <td><span className={`badge ${d.status === 'ACTIVE' ? 'badge-active' : d.status === 'REVOKED' ? 'badge-suspended' : 'badge-pending'}`}>{d.status}</span></td>
          <td>{d.requires_admin_approval ? 'Required' : 'Not required'}</td>
          <td className="muted" style={{ fontSize: 12 }}>{fmt(d.created_at)}</td>
          <td><button className="btn" disabled={!isSuper || d.status !== 'ACTIVE'}
            title={!isSuper ? 'Only SUPER_ADMIN may re-enrol.' : d.status !== 'ACTIVE' ? 'Only ACTIVE assignments may be re-enrolled.' : ''}
            onClick={() => { setTarget(d); setReason(''); setTyped(''); setError(''); }}>Re-enrol</button></td>
        </tr>)}
      </tbody></table>}
      {devicesQ.data && <div className="space-between" style={{ padding: 12 }}>
        <div className="muted" style={{ fontSize: 12 }}>{devicesQ.data.count} total</div>
        <div className="row">
          <button className="btn" disabled={!devicesQ.data.previous} onClick={() => setPage(p => p - 1)}>Prev</button>
          <button className="btn" disabled={!devicesQ.data.next} onClick={() => setPage(p => p + 1)}>Next</button>
        </div>
      </div>}
    </div>

    {target && <div role="presentation" style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.45)', display: 'grid', placeItems: 'center', padding: 16, zIndex: 50 }}>
      <div className="card" role="dialog" aria-modal="true" style={{ width: 'min(480px,100%)', padding: 20 }}>
        <h2 style={{ marginTop: 0 }}>Re-enrol device</h2>
        <p><strong>{target.device_label}</strong> · {target.employee_name} · {target.employee_code}</p>
        <div className="banner banner-warn" role="note">This revokes the current device key and push token, stops active support sessions, revokes unused invitations, resets the assignment to PENDING and creates a fresh 72-hour invitation. No data or audit history is deleted.</div>
        <label className="muted" style={{ display: 'block', fontSize: 12, marginTop: 12 }}>Reason (minimum 8 characters)</label>
        <input className="input" value={reason} minLength={8} maxLength={500} onChange={e => setReason(e.target.value)} placeholder="e.g. Device reported lost by employee" />
        <label className="muted" style={{ display: 'block', fontSize: 12, marginTop: 10 }}>Type <strong>RE-ENROL</strong> to confirm</label>
        <input className="input" value={typed} onChange={e => setTyped(e.target.value)} placeholder="RE-ENROL" />
        <div className="row" style={{ marginTop: 16, justifyContent: 'flex-end' }}>
          <button className="btn" disabled={reenrol.isPending} onClick={() => setTarget(null)}>Cancel</button>
          <button className="btn btn-primary" disabled={reenrol.isPending || reason.trim().length < 8 || typed !== 'RE-ENROL'}
            onClick={() => reenrol.mutate()}>{reenrol.isPending ? 'Revoking…' : 'Re-enrol'}</button>
        </div>
      </div>
    </div>}
  </div>;
}
