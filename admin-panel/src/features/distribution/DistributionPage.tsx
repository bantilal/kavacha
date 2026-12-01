import { useMemo, useState } from 'react';
import { CheckCircle2, Clock3, XCircle, Minus } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { DistributionRow, UpdateStatusRow } from '../../types';

type Filter = 'all' | 'in_progress' | 'failed' | 'update_due';

/** Devices without a heartbeat show "Never"; no invalid Date parse in the console. */
const heartbeatLabel = (value?: string | null): string => value ? new Date(value).toLocaleString() : 'Never';

function Cell({ state }: { state: 'yes' | 'pending' | 'failed' | 'no' }) {
  if (state === 'yes') return <span title="Confirmed" style={{ color: '#16a34a' }}><CheckCircle2 size={18} /></span>;
  if (state === 'pending') return <span title="Pending" style={{ color: '#f59e0b' }}><Clock3 size={18} /></span>;
  if (state === 'failed') return <span title="Failed" style={{ color: '#dc2626' }}><XCircle size={18} /></span>;
  return <span title="Not reached" className="muted"><Minus size={18} /></span>;
}

export default function DistributionPage() {
  const [filter, setFilter] = useState<Filter>('all');
  const q = useQuery({ queryKey: ['distribution'], queryFn: async () => (await api.get<{ results: DistributionRow[] }>('/admin/distribution/')).data });
  const updatesQ = useQuery({ queryKey: ['update-status'], queryFn: async () => (await api.get<{ results: UpdateStatusRow[] }>('/admin/updates/status/')).data });
  const updatesByAssignment = useMemo(() => {
    const map = new Map<string, UpdateStatusRow>();
    (updatesQ.data?.results || []).forEach(row => map.set(row.assignment_id, row));
    return map;
  }, [updatesQ.data]);
  const all = useMemo(() => q.data?.results || [], [q.data]);
  const rows = useMemo(() => all.filter(r => {
    if (filter === 'in_progress') return ['INVITED', 'LINK_OPENED', 'DOWNLOADED', 'INSTALLED_PENDING_LAUNCH', 'ADMIN_APPROVAL_PENDING'].includes(r.stage) || r.is_offline;
    if (filter === 'failed') return r.verification_failed || r.revoked;
    if (filter === 'update_due') return r.update_available;
    return true;
  }), [all, filter]);

  const kpi = (label: string, v: number) => <div className="card" style={{ padding: 16 }}><div className="muted" style={{ fontSize: 12 }}>{label}</div><div style={{ fontSize: 24, fontWeight: 700 }}>{v}</div></div>;
  const exportCsv = () => {
    const cols = ['employee_code', 'employee', 'device_label', 'stage', 'badge', 'invited', 'link_opened', 'downloaded', 'installed', 'awaiting_approval', 'active', 'is_offline', 'last_heartbeat_at', 'update_status'];
    const escape = (v: unknown) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const csv = [cols.join(','), ...rows.map(r => {
      const enriched = { ...r, update_status: updatesByAssignment.get(r.assignment_id)?.update_status || 'Unknown' };
      return cols.map(c => escape((enriched as unknown as Record<string, unknown>)[c])).join(',');
    })].join('\n');
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
    const a = document.createElement('a');
    a.href = url; a.download = 'distribution.csv'; a.click();
    URL.revokeObjectURL(url);
  };

  return <div className="page">
    <h1 className="page-title">Distribution & Tracking</h1>
    <p className="page-sub">Real onboarding stages from device events and heartbeats. Download alone never means installed.</p>
    <div className="grid4" style={{ marginBottom: 16 }}>
      {kpi('Assignments', all.length)}
      {kpi('Invited', all.filter(r => r.invited).length)}
      {kpi('Downloaded', all.filter(r => r.downloaded).length)}
      {kpi('Active', all.filter(r => r.active).length)}
    </div>
    {all.some(r => !r.last_heartbeat_at) && <div className="muted" style={{ fontSize: 12, marginBottom: 12 }}>
      {all.filter(r => !r.last_heartbeat_at).length} assignment(s) have no heartbeat yet; shown as "Never" below.
    </div>}
    <div className="card">
      <div className="row" style={{ padding: 16, gap: 8 }}>
        <select className="select" value={filter} onChange={e => setFilter(e.target.value as Filter)}>
          <option value="all">All</option>
          <option value="in_progress">In progress</option>
          <option value="failed">Failed</option>
          <option value="update_due">Update due</option>
        </select>
        <button className="btn" onClick={exportCsv} disabled={rows.length === 0}>Export CSV</button>
      </div>
      {q.isLoading && <div style={{ padding: 24 }}>Loading...</div>}
      {q.error && <div style={{ padding: 24, color: 'var(--danger)' }}>Failed to load distribution. Please refresh.</div>}
      {q.data && <table className="table"><thead><tr>
        <th>Employee</th><th>Device</th><th>Invited</th><th>Link opened</th><th>Downloaded</th><th>Installed</th><th>Awaiting approval</th><th>Active</th><th>Last heartbeat</th><th>Update</th><th>Stage</th>
      </tr></thead><tbody>
        {rows.map(r => <tr key={r.assignment_id}>
          <td>{r.employee}<div className="muted" style={{ fontSize: 12 }}>{r.employee_code}</div></td>
          <td>{r.device_label}<div className="muted" style={{ fontSize: 12 }}>{r.device_model || r.badge}</div></td>
          <td><Cell state={r.invited ? 'yes' : 'no'} /></td>
          <td><Cell state={r.link_opened ? 'yes' : 'no'} /></td>
          <td><Cell state={r.downloaded ? 'yes' : 'no'} /></td>
          <td><Cell state={r.verification_failed ? 'failed' : r.installed || r.first_launch ? 'yes' : r.downloaded ? 'pending' : 'no'} /></td>
          <td><Cell state={r.awaiting_approval ? 'pending' : r.active ? 'yes' : 'no'} /></td>
          <td><Cell state={r.active ? (r.is_offline ? 'failed' : 'yes') : 'no'} /></td>
          <td className={r.last_heartbeat_at ? '' : 'muted'}>{heartbeatLabel(r.last_heartbeat_at)}</td>
          <td>{updatesQ.isLoading ? <span className="muted">Loading…</span> : updatesQ.error ? <span style={{ color: 'var(--danger)' }}>Unavailable</span> : <span className={`badge ${updatesByAssignment.get(r.assignment_id)?.update_status === 'Failed' ? 'badge-suspended' : updatesByAssignment.get(r.assignment_id)?.update_status === 'Installed' ? 'badge-active' : 'badge-pending'}`}>{updatesByAssignment.get(r.assignment_id)?.update_status || 'Unknown'}</span>}</td>
          <td><span className="badge badge-pending">{r.badge}</span></td>
        </tr>)}
      </tbody></table>}
      {q.data && rows.length === 0 && <div style={{ padding: 24 }} className="muted">No assignments match this filter.</div>}
    </div>
  </div>;
}
