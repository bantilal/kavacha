import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../services/api';

export default function RegisterEmployeePage() {
  const nav = useNavigate();
  const [form, setForm] = useState({ employee_code:'', full_name:'', email:'', phone:'', team:'', status:'INVITED', ownership_type:'COMPANY', device_label:'', release_channel:'production', min_app_version:'', requires_admin_approval:false });
  const [err, setErr] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);
  const set = (k:string,v:string|boolean)=>setForm(f=>({...f,[k]:v}));
  const submit = async (e:React.FormEvent) => {
    e.preventDefault(); setErr(null); setLoading(true);
    try {
      const emp = (await api.post('/admin/employees/', { employee_code:form.employee_code, full_name:form.full_name, email:form.email, phone:form.phone, team:form.team, status:form.status })).data;
      await api.post('/admin/device-assignments/', { employee:emp.id, ownership_type:form.ownership_type, device_label:form.device_label||`${form.full_name.split(' ')[0]} Device`, release_channel:form.release_channel, min_app_version:form.min_app_version, requires_admin_approval:form.ownership_type==='BYOD' || form.requires_admin_approval, allow_multiple_devices:false });
      nav(`/employees/${emp.id}`);
    } catch (e: unknown) { const data = (e as { response?: { data?: Record<string, unknown> } })?.response?.data; setErr(data || {detail:'Failed to create employee.'}); }
    finally { setLoading(false); }
  };
  const fieldErr = (k:string)=> err?.[k] ? <div style={{color:'var(--danger)',fontSize:12,marginTop:4}}>{String(err[k])}</div> : null;
  return <div className="page">
    <h1 className="page-title">Register employee & assign device</h1>
    <p className="page-sub">Creates an employee and initial device assignment. Enrollment invitation comes in Phase 2.</p>
    <form className="card" style={{padding:24,maxWidth:760}} onSubmit={submit}>
      {err?.detail ? <div style={{color:'var(--danger)',marginBottom:12}}>{String(err.detail)}</div> : null}
      <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:14}}>
        <div className="field"><label className="label">Employee code</label><input className="input" value={form.employee_code} onChange={e=>set('employee_code',e.target.value)} required />{fieldErr('employee_code')}</div>
        <div className="field"><label className="label">Full name</label><input className="input" value={form.full_name} onChange={e=>set('full_name',e.target.value)} required />{fieldErr('full_name')}</div>
        <div className="field"><label className="label">Email</label><input className="input" type="email" value={form.email} onChange={e=>set('email',e.target.value)} required />{fieldErr('email')}</div>
        <div className="field"><label className="label">Phone</label><input className="input" value={form.phone} onChange={e=>set('phone',e.target.value)} placeholder="+919900000000" required />{fieldErr('phone')}</div>
        <div className="field"><label className="label">Team</label><input className="input" value={form.team} onChange={e=>set('team',e.target.value)} /></div>
        <div className="field"><label className="label">Status</label><select className="select" value={form.status} onChange={e=>set('status',e.target.value)}><option>INVITED</option><option>ACTIVE</option><option>SUSPENDED</option></select></div>
      </div>
      <hr style={{border:0,borderTop:'1px solid var(--line)',margin:'8px 0 18px'}}/>
      <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:14}}>
        <div className="field"><label className="label">Ownership</label><select className="select" value={form.ownership_type} onChange={e=>set('ownership_type',e.target.value)}><option value="COMPANY">Company</option><option value="BYOD">BYOD</option></select></div>
        <div className="field"><label className="label">Device label</label><input className="input" value={form.device_label} onChange={e=>set('device_label',e.target.value)} placeholder="Aarav Device" /></div>
        <div className="field"><label className="label">Release channel</label><select className="select" value={form.release_channel} onChange={e=>set('release_channel',e.target.value)}><option value="development">development</option><option value="staging">staging</option><option value="production">production</option></select></div>
        <div className="field"><label className="label">Min app version</label><input className="input" value={form.min_app_version} onChange={e=>set('min_app_version',e.target.value)} placeholder="1.0.0" /></div>
      </div>
      <label style={{display:'flex',gap:8,alignItems:'center',fontSize:13,marginBottom:16}}><input type="checkbox" checked={form.requires_admin_approval||form.ownership_type==='BYOD'} onChange={e=>set('requires_admin_approval',e.target.checked)} /> Requires admin approval (forced for BYOD)</label>
      <div className="row"><button className="btn btn-primary" disabled={loading}>{loading?'Creating...':'Create employee & assignment'}</button><button type="button" className="btn" onClick={()=>nav('/employees')}>Cancel</button></div>
    </form>
  </div>;
}
