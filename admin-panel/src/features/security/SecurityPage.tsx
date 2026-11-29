import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { Paginated, SecurityAlert } from '../../types';

export default function SecurityPage() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey:['alerts'], queryFn: async()=> (await api.get<Paginated<SecurityAlert>>('/admin/security/alerts/')).data });
  const resolveM = useMutation({ mutationFn: async(id:string)=> (await api.post(`/admin/security/alerts/${id}/resolve/`)).data, onSuccess:()=>qc.invalidateQueries({queryKey:['alerts']}) });
  return <div className="page">
    <h1 className="page-title">Security Centre</h1>
    <p className="page-sub">Security alerts, failed verifications, and resolution workflow. New alerts appear as live toasts (WebSocket with polling fallback).</p>
    <div className="card">
      {q.isLoading && <div style={{padding:24}}>Loading...</div>}
      {q.error && <div style={{padding:24,color:'var(--danger)'}}>Failed to load alerts.</div>}
      {q.data && <table className="table"><thead><tr><th>Time</th><th>Severity</th><th>Type</th><th>Employee</th><th>Details</th><th>Status</th><th>Action</th></tr></thead><tbody>
        {q.data.results.map(a => <tr key={a.id}><td>{new Date(a.created_at).toLocaleString()}</td><td><span className={`badge ${a.severity==='HIGH'||a.severity==='CRITICAL'?'badge-suspended':'badge-pending'}`}>{a.severity}</span></td><td>{a.alert_type}</td><td>{a.employee_name || '-'}<div className="muted" style={{fontSize:12}}>{a.assignment_label||''}</div></td><td style={{fontSize:12,maxWidth:260}}>{JSON.stringify(a.details)}</td><td>{a.resolved_at?'Resolved':'Open'}</td><td>{!a.resolved_at && <button className="btn" onClick={()=>resolveM.mutate(a.id)}>Resolve</button>}</td></tr>)}
      </tbody></table>}
      {q.data && q.data.results.length===0 && <div style={{padding:24}} className="muted">No security alerts.</div>}
    </div>
  </div>;
}
