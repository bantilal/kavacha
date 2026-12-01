import { useParams } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { Employee, Paginated, DeviceAssignment, TimelineEvent, TimelineResponse } from '../../types';

const FAILURE_EVENTS = new Set(['VERIFICATION_FAILED', 'ENROLLMENT_REJECTED', 'OTP_FAILED', 'INSTALL_ERROR']);

/** Show the reason already recorded in the event metadata; never invent one. */
function eventLabel(ev: TimelineEvent): string {
  const meta = ev.metadata || {};
  const reason = typeof meta.reason === 'string' ? meta.reason.trim() : '';
  if (FAILURE_EVENTS.has(ev.event_type)) return reason ? `Enrollment failed: ${reason}` : `${ev.event_type} (no reason reported)`;
  if (ev.event_type === 'OTP_SENT') return meta.dev_mode ? 'OTP generated (dev display)' : 'OTP sent by email';
  return ev.event_type;
}

export default function EmployeeDetailPage() {
  const { id } = useParams();
  const qc = useQueryClient();
  const empQ = useQuery({ queryKey:['employee',id], queryFn: async()=> (await api.get<Employee>(`/admin/employees/${id}/`)).data });
  const devQ = useQuery({ queryKey:['employee-devices',id], queryFn: async()=> (await api.get<Paginated<DeviceAssignment>>('/admin/device-assignments/', {params:{employee:id}})).data });
  const asg = devQ.data?.results?.[0];
  const timelineQ = useQuery({ queryKey:['timeline',asg?.id], enabled: !!asg?.id, queryFn: async()=> (await api.get<TimelineResponse>(`/admin/device-assignments/${asg!.id}/timeline/`)).data });
  const suspend = useMutation({ mutationFn: async()=> (await api.post(`/admin/employees/${id}/suspend/`)).data, onSuccess: ()=>{ qc.invalidateQueries({queryKey:['employee',id]}); qc.invalidateQueries({queryKey:['employees']}); }});
  const activate = useMutation({ mutationFn: async()=> (await api.post(`/admin/employees/${id}/activate/`)).data, onSuccess: ()=>{ qc.invalidateQueries({queryKey:['employee',id]}); qc.invalidateQueries({queryKey:['employees']}); }});
  const approve = useMutation({ mutationFn: async()=> (await api.post(`/admin/device-assignments/${asg!.id}/approve/`)).data, onSuccess: ()=>{ qc.invalidateQueries({queryKey:['employee-devices',id]}); qc.invalidateQueries({queryKey:['timeline',asg?.id]}); }});
  const reject = useMutation({ mutationFn: async()=> (await api.post(`/admin/device-assignments/${asg!.id}/reject/`)).data, onSuccess: ()=>{ qc.invalidateQueries({queryKey:['employee-devices',id]}); qc.invalidateQueries({queryKey:['timeline',asg?.id]}); }});
  const revoke = useMutation({ mutationFn: async()=> (await api.post(`/admin/device-assignments/${asg!.id}/revoke/`)).data, onSuccess: ()=>{ qc.invalidateQueries({queryKey:['employee-devices',id]}); qc.invalidateQueries({queryKey:['timeline',asg?.id]}); }});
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
        {devQ.data?.results.map(d => <div key={d.id} style={{padding:'10px 0',borderBottom:'1px solid var(--line)'}}>
          <div style={{fontWeight:600}}>{d.device_label}</div>
          <div className="muted" style={{fontSize:12}}>{d.ownership_type} · <span className={`badge badge-${String(d.status).toLowerCase().includes('pending')?'pending':String(d.status).toLowerCase()==='active'?'active':'suspended'}`}>{d.status}</span></div>
          {(d.status as string)==='ADMIN_APPROVAL_PENDING' && <div className="muted" style={{fontSize:12,marginTop:6}}>Device has completed verification and is awaiting admin approval.</div>}
          {(d.status as string)==='PENDING' && <div className="muted" style={{fontSize:12,marginTop:6}}>Enrollment not started yet. Create/send an invitation from Enrollment, then device must complete OTP + verification before approval appears.</div>}
          <div className="row" style={{marginTop:8}}>
            {(d.status as string)==='ADMIN_APPROVAL_PENDING' && <><button className="btn btn-primary" onClick={()=>{ if(window.confirm('Approve this device enrollment?')) approve.mutate(); }} disabled={approve.isPending}>Approve device</button><button className="btn" onClick={()=>{ if(window.confirm('Reject this device enrollment?')) reject.mutate(); }} disabled={reject.isPending}>Reject</button></>}
            {d.status!=='REVOKED' && <button className="btn btn-danger" onClick={()=>{ if(window.confirm('Revoke this device assignment?')) revoke.mutate(); }} disabled={revoke.isPending}>Revoke</button>}
          </div>
        </div>)}
      </div>
    </div>
    <div className="card" style={{padding:20, marginTop:16}}><h3 style={{marginTop:0}}>Timeline</h3>
      {timelineQ.data?.last_heartbeat && <div className="muted" style={{fontSize:12,marginBottom:12,padding:'8px 10px',background:'var(--bg)',borderRadius:6}}>
        Last heartbeat: {new Date(timelineQ.data.last_heartbeat.recorded_at).toLocaleString()} · v{timelineQ.data.last_heartbeat.version_code ?? '-'} · {timelineQ.data.last_heartbeat.device_model || 'unknown device'} · {timelineQ.data.last_heartbeat.battery_pct ?? '-'}% · {timelineQ.data.last_heartbeat.network_type || '-'} · {timelineQ.data.last_heartbeat.app_state}
      </div>}
      {timelineQ.data && !timelineQ.data.last_heartbeat && <div className="muted" style={{fontSize:12,marginBottom:12}}>No heartbeat received yet.</div>}
      {timelineQ.isLoading && <div className="muted">Loading timeline...</div>}
      {timelineQ.error && <div style={{color:'var(--danger)'}}>Failed to load timeline.</div>}
      {timelineQ.data?.events?.length===0 && <div className="muted">No events yet.</div>}
      {timelineQ.data?.events?.map(ev => {
        const meta = (ev.metadata || {}) as Record<string, unknown>;
        return <div key={ev.id} style={{padding:'8px 0',borderBottom:'1px solid var(--line)',fontSize:13}}>
          <strong>{eventLabel(ev)}</strong> {Boolean(meta.dev_mode) && <span className="badge" style={{background:'#f59e0b',color:'#111',marginLeft:6}}>dev mode</span>} <span className="muted">{new Date(ev.created_at).toLocaleString()}</span>
        </div>;
      })}
    </div>
  </div>;
}
