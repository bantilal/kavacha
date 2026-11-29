import { useEffect, useState } from 'react';
import { api, getToken } from '../api';

export default function HomeScreen(){
  const [status,setStatus]=useState<any>(null);
  const [err,setErr]=useState('');
  useEffect(()=>{ (async()=>{
    try{ const token=await getToken('device_access'); const r=await api.get('/devices/status/', {headers:{Authorization:`Bearer ${token}`}}); setStatus(r.data); }
    catch(e:any){ setErr(e?.response?.data?.detail || 'Not authorized or not active.'); }
  })(); },[]);
  return <div className="card">
    <h2>Kavach Device Status</h2>
    {err && <div className="banner banner-warn">{err}</div>}
    {status && <div className="banner banner-ok">Active: {String(status.installation_active)} · Assignment: {status.assignment_status}</div>}
    <p className="muted">Work-scope monitoring only. You can view collected data in Privacy & Data (Phase 5).</p>
  </div>;
}
