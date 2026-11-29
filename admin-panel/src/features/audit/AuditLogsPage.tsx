import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { Paginated, AuditLog } from '../../types';

export default function AuditLogsPage() {
  const [action, setAction] = useState(''); const [objectType, setObjectType] = useState(''); const [page, setPage] = useState(1);
  const { data, isLoading, error } = useQuery({
    queryKey:['audit', action, objectType, page],
    queryFn: async()=> (await api.get<Paginated<AuditLog>>('/admin/audit-logs/', { params:{ action:action||undefined, object_type:objectType||undefined, page } })).data
  });
  return <div className="page">
    <h1 className="page-title">Audit logs</h1><p className="page-sub">Append-only record of sensitive actions.</p>
    <div className="card" style={{padding:16, marginBottom:16}}><div className="row" style={{flexWrap:'wrap'}}>
      <input className="input" placeholder="Filter action..." value={action} onChange={e=>{setAction(e.target.value); setPage(1);}} style={{maxWidth:240}} />
      <input className="input" placeholder="Filter object type..." value={objectType} onChange={e=>{setObjectType(e.target.value); setPage(1);}} style={{maxWidth:240}} />
    </div></div>
    <div className="card">
      {isLoading && <div style={{padding:24}}>Loading audit logs...</div>}
      {error && <div style={{padding:24,color:'var(--danger)'}}>Failed to load audit logs. You may not have permission.</div>}
      {data && data.results.length===0 && <div style={{padding:24}} className="muted">No audit entries.</div>}
      {data && data.results.length>0 && <table className="table"><thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Object</th><th>IP</th></tr></thead><tbody>
        {data.results.map(l => <tr key={l.id}><td>{new Date(l.created_at).toLocaleString()}</td><td>{l.actor_email||'system'}</td><td><code style={{fontSize:12}}>{l.action}</code></td><td>{l.object_type} <span className="muted">{l.object_id}</span></td><td>{l.ip||'-'}</td></tr>)}
      </tbody></table>}
      {data && <div className="space-between" style={{padding:12}}><div className="muted" style={{fontSize:12}}>{data.count} total</div><div className="row"><button className="btn" disabled={!data.previous} onClick={()=>setPage(p=>p-1)}>Prev</button><button className="btn" disabled={!data.next} onClick={()=>setPage(p=>p+1)}>Next</button></div></div>}
    </div>
  </div>;
}
