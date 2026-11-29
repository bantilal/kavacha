import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { api } from '../../services/api';
import type { Paginated, Employee } from '../../types';

export default function EmployeesPage() {
  const [q, setQ] = useState(''); const [status, setStatus] = useState(''); const [page, setPage] = useState(1);
  const { data, isLoading, error } = useQuery({
    queryKey:['employees', q, status, page],
    queryFn: async()=> (await api.get<Paginated<Employee>>('/admin/employees/', { params:{ search:q||undefined, status:status||undefined, page } })).data
  });
  return <div className="page">
    <div className="space-between" style={{marginBottom:20}}>
      <div><h1 className="page-title">Employees</h1><p className="page-sub">Register, manage and assign devices.</p></div>
      <Link to="/employees/new" className="btn btn-primary">Add employee</Link>
    </div>
    <div className="card" style={{padding:16, marginBottom:16}}>
      <div className="row" style={{flexWrap:'wrap'}}>
        <input className="input" placeholder="Search name, code, email..." value={q} onChange={e=>{setQ(e.target.value); setPage(1);}} style={{maxWidth:320}} />
        <select className="select" value={status} onChange={e=>{setStatus(e.target.value); setPage(1);}} style={{maxWidth:180}}>
          <option value="">All statuses</option><option value="INVITED">Invited</option><option value="ACTIVE">Active</option><option value="SUSPENDED">Suspended</option>
        </select>
      </div>
    </div>
    <div className="card">
      {isLoading && <div style={{padding:24}}>Loading employees...</div>}
      {error && <div style={{padding:24,color:'var(--danger)'}}>Failed to load employees.</div>}
      {data && data.results.length===0 && <div style={{padding:24}} className="muted">No employees found.</div>}
      {data && data.results.length>0 && <table className="table"><thead><tr><th>Employee</th><th>Code</th><th>Team</th><th>Status</th><th>Created</th></tr></thead><tbody>
        {data.results.map(e => <tr key={e.id}><td><Link to={`/employees/${e.id}`} style={{fontWeight:600}}>{e.full_name}</Link><div className="muted" style={{fontSize:12}}>{e.email}</div></td><td>{e.employee_code}</td><td>{e.team||'-'}</td><td><span className={`badge badge-${e.status.toLowerCase()}`}>{e.status}</span></td><td>{new Date(e.created_at).toLocaleDateString()}</td></tr>)}
      </tbody></table>}
      {data && <div className="space-between" style={{padding:12}}><div className="muted" style={{fontSize:12}}>{data.count} total</div><div className="row"><button className="btn" disabled={!data.previous} onClick={()=>setPage(p=>p-1)}>Prev</button><button className="btn" disabled={!data.next} onClick={()=>setPage(p=>p+1)}>Next</button></div></div>}
    </div>
  </div>;
}
