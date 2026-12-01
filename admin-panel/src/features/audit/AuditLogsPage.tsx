import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { Paginated, AuditLog } from '../../types';

function csvSafe(value: string): string {
  return /^[=+\-@]/.test(value) ? `'${value}` : value;
}

export default function AuditLogsPage() {
  const [action, setAction] = useState(''); const [objectType, setObjectType] = useState(''); const [page, setPage] = useState(1);
  const [exportError, setExportError] = useState(''); const [exporting, setExporting] = useState(false);
  const { data, isLoading, error } = useQuery({
    queryKey:['audit', action, objectType, page],
    queryFn: async()=> (await api.get<Paginated<AuditLog>>('/admin/audit-logs/', { params:{ action:action||undefined, object_type:objectType||undefined, page } })).data
  });
  const exportCsv = async () => {
    setExportError(''); setExporting(true);
    try {
      const response = await api.get<Blob>('/admin/audit-logs/export/', {
        params: { action: action || undefined, object_type: objectType || undefined, limit: 10000 },
        responseType: 'blob',
      });
      const url = URL.createObjectURL(response.data);
      const link = document.createElement('a');
      link.href = url;
      link.download = `kavach-audit-${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch {
      setExportError('Export failed. You may not have permission or the server rejected the request.');
    } finally {
      setExporting(false);
    }
  };
  return <div className="page">
    <h1 className="page-title">Audit logs</h1><p className="page-sub">Append-only record of sensitive actions. Exports are themselves audited and never contain secret values.</p>
    <div className="card" style={{padding:16, marginBottom:16}}><div className="row" style={{flexWrap:'wrap'}}>
      <input className="input" placeholder="Filter action..." aria-label="Filter action" value={action} onChange={e=>{setAction(e.target.value); setPage(1);}} style={{maxWidth:240}} />
      <input className="input" placeholder="Filter object type..." aria-label="Filter object type" value={objectType} onChange={e=>{setObjectType(e.target.value); setPage(1);}} style={{maxWidth:240}} />
      <button className="btn" disabled={exporting} onClick={() => void exportCsv()}>{exporting ? 'Exporting…' : 'Export CSV'}</button>
    </div>
      {exportError && <div className="banner banner-warn" role="alert" style={{marginTop:8}}>{exportError}</div>}
    </div>
    <div className="card">
      {isLoading && <div style={{padding:24}}>Loading audit logs...</div>}
      {error && <div style={{padding:24,color:'var(--danger)'}}>Failed to load audit logs. You may not have permission.</div>}
      {data && data.results.length===0 && <div style={{padding:24}} className="muted">No audit entries.</div>}
      {data && data.results.length>0 && <table className="table"><thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Object</th><th>IP</th></tr></thead><tbody>
        {data.results.map(l => <tr key={l.id}><td>{new Date(l.created_at).toLocaleString()}</td><td>{l.actor_email||'system'}</td><td><code style={{fontSize:12}}>{csvSafe(l.action)}</code></td><td>{csvSafe(l.object_type)} <span className="muted">{csvSafe(l.object_id)}</span></td><td>{l.ip||'-'}</td></tr>)}
      </tbody></table>}
      {data && <div className="space-between" style={{padding:12}}><div className="muted" style={{fontSize:12}}>{data.count} total</div><div className="row"><button className="btn" disabled={!data.previous} onClick={()=>setPage(p=>p-1)}>Prev</button><button className="btn" disabled={!data.next} onClick={()=>setPage(p=>p+1)}>Next</button></div></div>}
    </div>
  </div>;
}
