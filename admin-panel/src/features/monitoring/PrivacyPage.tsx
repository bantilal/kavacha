import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import { useAuth } from '../../app/auth';
import type { PrivacyRequestRow, RetentionInfo } from '../../types';

const fmt = (v?: string | null) => v ? new Date(v).toLocaleString() : '—';

export default function PrivacyPage() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const canManage = user?.role === 'SUPER_ADMIN' || user?.role === 'ORG_ADMIN';
  const [error, setError] = useState('');
  const [confirm, setConfirm] = useState<PrivacyRequestRow | null>(null);

  const reqQ = useQuery({ queryKey: ['privacy-requests'], queryFn: async () => (await api.get<{ results: PrivacyRequestRow[] }>('/admin/privacy/requests/')).data });
  const retQ = useQuery({ queryKey: ['retention'], queryFn: async () => (await api.get<RetentionInfo>('/admin/privacy/retention/')).data });

  const action = useMutation({
    mutationFn: async ({ id, act, body }: { id: string; act: string; body?: object }) => {
      setError('');
      const r = await api.post(`/admin/privacy/requests/${id}/${act}/`, body || {});
      return r.data;
    },
    onSuccess: (data) => {
      if (data?.export) {
        const blob = new Blob([JSON.stringify(data.export, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `kavach-work-data-${data.id}.json`;
        a.click();
        URL.revokeObjectURL(url);
      }
      setConfirm(null);
      qc.invalidateQueries({ queryKey: ['privacy-requests'] });
      qc.invalidateQueries({ queryKey: ['retention'] });
    },
    onError: (e: unknown) => setError(String((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || (e as Error).message)),
  });

  const rows = reqQ.data?.results || [];
  return <div className="page">
    <h1 className="page-title">Privacy & data requests</h1>
    <p className="page-sub">Employee-initiated work-monitoring export and erasure requests. Audit history and installation events are append-only and are never deleted.</p>

    <div className="card" style={{ padding: 16, marginBottom: 16 }}>
      <h3 style={{ marginTop: 0 }}>Retention policy</h3>
      {retQ.isLoading && <p className="muted">Loading policy…</p>}
      {retQ.error && <p style={{ color: 'var(--danger)' }}>Failed to load retention policy.</p>}
      {retQ.data && <>
        <div className="grid4">
          <div><div className="muted" style={{ fontSize: 12 }}>Work usage retention</div><strong>{retQ.data.monitoring_retention_days} days</strong></div>
          <div><div className="muted" style={{ fontSize: 12 }}>Heartbeat retention</div><strong>{retQ.data.heartbeat_retention_days} days</strong></div>
          <div><div className="muted" style={{ fontSize: 12 }}>Usage rows</div><strong>{retQ.data.usage_rows}</strong></div>
          <div><div className="muted" style={{ fontSize: 12 }}>Heartbeat rows</div><strong>{retQ.data.heartbeat_rows}</strong></div>
        </div>
        <p className="muted" style={{ fontSize: 12, marginBottom: 0 }}>Pending requests: {retQ.data.pending_requests} · Maintenance: {retQ.data.maintenance_commands.join(' · ')} · Append-only: {retQ.data.append_only.join(', ')}</p>
      </>}
    </div>

    <div className="card">
      <div style={{ padding: 12, borderBottom: '1px solid var(--line)' }}><strong>Requests</strong></div>
      {reqQ.isLoading && <div style={{ padding: 24 }}>Loading…</div>}
      {reqQ.error && <div style={{ padding: 24, color: 'var(--danger)' }}>Failed to load requests.</div>}
      {reqQ.data && rows.length === 0 && <div style={{ padding: 24 }} className="muted">No privacy requests yet.</div>}
      {reqQ.data && rows.length > 0 && <table className="table"><thead><tr><th>Employee</th><th>Type</th><th>Reason</th><th>Status</th><th>Created</th><th>Action</th></tr></thead><tbody>
        {rows.map(r => <tr key={r.id}>
          <td>{r.employee}<div className="muted" style={{ fontSize: 12 }}>{r.employee_code}</div></td>
          <td>{r.request_type}</td>
          <td className="muted">{r.reason || '—'}</td>
          <td><span className={`badge ${r.status === 'COMPLETED' ? 'badge-active' : r.status === 'PENDING' ? 'badge-pending' : r.status === 'REJECTED' ? 'badge-suspended' : ''}`}>{r.status}</span></td>
          <td>{fmt(r.created_at)}</td>
          <td className="row" style={{ gap: 6 }}>
            {r.status === 'PENDING' && <>
              <button className="btn" disabled={!canManage || action.isPending} onClick={() => action.mutate({ id: r.id, act: 'decision', body: { decision: 'APPROVED' } })}>Approve</button>
              <button className="btn" disabled={!canManage || action.isPending} onClick={() => action.mutate({ id: r.id, act: 'decision', body: { decision: 'REJECTED' } })}>Reject</button>
            </>}
            {r.status === 'APPROVED' && <button className="btn btn-primary" disabled={!canManage || action.isPending} onClick={() => {
              if (r.request_type === 'DELETE') setConfirm(r);
              else action.mutate({ id: r.id, act: 'complete' });
            }}>{r.request_type === 'DELETE' ? 'Review deletion' : 'Generate export'}</button>}
            {r.status === 'COMPLETED' && <span className="muted" style={{ fontSize: 12 }}>{fmt(r.resolved_at)}</span>}
          </td>
        </tr>)}
      </tbody></table>}
    </div>
    {error && <div className="banner banner-warn" role="alert" style={{ marginTop: 12 }}>{error}</div>}
    {confirm && <div role="presentation" style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.45)', display: 'grid', placeItems: 'center', padding: 16, zIndex: 50 }}>
      <div className="card" role="dialog" aria-modal="true" style={{ width: 'min(440px,100%)', padding: 20 }}>
        <h2 style={{ marginTop: 0 }}>Confirm data deletion</h2>
        <p>This deletes work-monitoring samples (heartbeats and approved-app foreground time) for {confirm.employee}. Audit logs, installation events and the request record remain.</p>
        <div className="row" style={{ justifyContent: 'flex-end' }}>
          <button className="btn" onClick={() => setConfirm(null)}>Cancel</button>
          <button className="btn btn-primary" disabled={action.isPending} onClick={() => action.mutate({ id: confirm.id, act: 'complete' })}>Delete monitoring samples</button>
        </div>
      </div>
    </div>}
  </div>;
}
