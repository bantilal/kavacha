import { useParams } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { Employee, Paginated, DeviceAssignment } from '../../types';

export default function EmployeeDetailPage() {
  const { id } = useParams();
  const qc = useQueryClient();
  const empQ = useQuery({ queryKey:['employee',id], queryFn: async()=> (await api.get<Employee>(`/admin/employees/${id}/`)).data });
  const devQ = useQuery({ queryKey:['employee-devices',id], queryFn: async()=> (await api.get<Paginated<DeviceAssignment>>('/admin/device-assignments/', {params:{employee:id}})).data });
  const suspend = useMutation({ mutationFn: async()=> (await api.post(`/admin/employees/${id}/suspend/`)).data, onSuccess: ()=>{ qc.invalidateQueries({queryKey:['employee',id]}); qc.invalidateQueries({queryKey:['employees']}); }});
  const activate = useMutation({ mutationFn: async()=> (await api.post(`/admin/employees/${id}/activate/`)).data, onSuccess: ()=>{ qc.invalidateQueries({queryKey:['employee',id]}); qc.invalidateQueries({queryKey:['employees']}); }});
  if (empQ.isLoading) return <div className="page">Loading...</div>;
  if (empQ.error || !empQ.data) return <div className="page"><div className="card" style={{padding:24,color:'var(--danger)'}}>Failed to load employee.</div></div>;
  const e = empQ.data;
  return <div className="page">
    <div className="space-between" style={{marginBottom:20}}>
      <div><h1 className="page-title">{e.full_name}</h1><p className="page-sub">{e.employee_code} · {e.email}</p></div>
      <div className="row">
        {e.status !== 'SUSPENDED' ? <button className="btn btn-danger" onClick={()=>suspend.mutate()} disabled={suspend.isPending}>Suspend</button>
        : <button className="btn btn-primary" onClick={()=>activate.mutate()} disabled={activate.isPending}>Activate</button>}
      </div>
    </div>
    <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:16}}>
      <div className="card" style={{padding:20}}><h3 style={{marginTop:0}}>Profile</h3>
        <div className="muted">Phone</div><div style={{marginBottom:10}}>{e.phone}</div>
        <div className="muted">Team</div><div style={{marginBottom:10}}>{e.team||'-'}</div>
        <div className="muted">Status</div><div><span className={`badge badge-${e.status.toLowerCase()}`}>{e.status}</span></div>
      </div>
      <div className="card" style={{padding:20}}><h3 style={{marginTop:0}}>Assigned devices</h3>
        {devQ.isLoading && <div className="muted">Loading...</div>}
        {devQ.data && devQ.data.results.length===0 && <div className="muted">No device assignment yet.</div>}
        {devQ.data?.results.map(d => <div key={d.id} style={{padding:'10px 0',borderBottom:'1px solid var(--line)'}}><div style={{fontWeight:600}}>{d.device_label}</div><div className="muted" style={{fontSize:12}}>{d.ownership_type} · {d.status}</div></div>)}
      </div>
    </div>
    <div className="card" style={{padding:20, marginTop:16}}><h3 style={{marginTop:0}}>Timeline</h3><p className="muted" style={{marginBottom:0}}>Detailed installation/enrollment timeline coming in Phase 3-4.</p></div>
  </div>;
}
