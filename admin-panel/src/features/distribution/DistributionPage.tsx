import { useQuery } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { DistributionRow } from '../../types';

export default function DistributionPage() {
  const q = useQuery({ queryKey:['distribution'], queryFn: async()=> (await api.get<{results:DistributionRow[]}>('/admin/distribution/')).data });
  const rows = q.data?.results || [];
  const kpi = (label:string, v:number)=> <div className="card" style={{padding:16}}><div className="muted" style={{fontSize:12}}>{label}</div><div style={{fontSize:24,fontWeight:700}}>{v}</div></div>;
  return <div className="page">
    <h1 className="page-title">Distribution & Tracking</h1><p className="page-sub">Invitation/open/download status per assignment (Phase 2 basic).</p>
    <div className="grid4" style={{marginBottom:16}}>
      {kpi('Assignments', rows.length)}
      {kpi('Invited', rows.filter(r=>r.invited).length)}
      {kpi('Link opened', rows.filter(r=>r.link_opened).length)}
      {kpi('Downloaded', rows.filter(r=>r.downloaded).length)}
    </div>
    <div className="card">
      {q.isLoading && <div style={{padding:24}}>Loading...</div>}
      {q.error && <div style={{padding:24,color:'var(--danger)'}}>Failed to load distribution.</div>}
      {q.data && <table className="table"><thead><tr><th>Employee</th><th>Device</th><th>Invited</th><th>Link opened</th><th>Downloaded</th><th>Invitation</th></tr></thead><tbody>
        {rows.map(r=> <tr key={r.assignment_id}><td>{r.employee}<div className="muted" style={{fontSize:12}}>{r.employee_code}</div></td><td>{r.device_label}</td><td>{r.invited?'✓':'—'}</td><td>{r.link_opened?'✓':'—'}</td><td>{r.downloaded?'✓':'—'}</td><td>{r.invitation_status||'-'}</td></tr>)}
      </tbody></table>}
      {q.data && rows.length===0 && <div style={{padding:24}} className="muted">No assignments yet.</div>}
    </div>
  </div>;
}
