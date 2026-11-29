import { useEffect, useState } from 'react';
import { api, getToken } from '../api';
import { startHeartbeatWorker } from '../services/heartbeatWorker';
import { queuedCount, reportAppOpened, reportInstallError, type SendResult } from '../services/reporting';
import { registerPushTokenIfConfigured, type PushStatus } from '../services/push';

export default function HomeScreen(){
  const [status,setStatus]=useState<any>(null);
  const [err,setErr]=useState('');
  const [queue,setQueue]=useState(0);
  const [push,setPush]=useState<PushStatus|null>(null);
  const [reportMsg,setReportMsg]=useState('');
  const [problemCode,setProblemCode]=useState('INSTALL_BLOCKED');

  useEffect(()=>{
    let alive=true;
    const stop=startHeartbeatWorker();
    (async()=>{
      try{
        const token=await getToken('device_access');
        const r=await api.get('/devices/status/', {headers:{Authorization:`Bearer ${token}`}});
        if(alive) setStatus(r.data);
      }catch(e:any){
        if(alive) setErr(e?.response?.data?.detail || 'Not authorized or not active.');
      }
      try{
        await reportAppOpened(); // device report only; server infers FIRST_LAUNCH
        if(alive) setQueue(await queuedCount());
        if(alive) setPush(await registerPushTokenIfConfigured());
      }catch{ /* reporting is best-effort; queue remains for the next heartbeat */ }
    })();
    return ()=>{ alive=false; stop(); };
  },[]);

  const reportProblem=async()=>{
    let result:SendResult='rejected';
    try{ result=await reportInstallError(problemCode, 'Reported by device user'); }
    catch{ /* keep the previous message */ }
    setReportMsg(result==='sent' ? 'Report sent.' : result==='queued' ? 'Queued until the server is reachable.' : 'Report could not be sent.');
    try{ setQueue(await queuedCount()); }catch{ /* ignore */ }
  };

  return <div className="card">
    <h2>Kavach Device Status</h2>
    {err && <div className="banner banner-warn">{err}</div>}
    {status && <div className="banner banner-ok">Active: {String(status.installation_active)} · Assignment: {status.assignment_status}</div>}
    <div className="muted" style={{fontSize:12,marginTop:10}}>
      Heartbeat every 15 minutes · Offline queue: {queue} · Push: {push==='skipped-no-config' ? 'not configured (token skipped)' : push==='deferred-to-production' ? 'deferred' : 'checking'}
    </div>
    <div className="row" style={{marginTop:12,gap:8}}>
      <select className="input" value={problemCode} onChange={e=>setProblemCode(e.target.value)}>
        <option value="INSTALL_BLOCKED">Install blocked</option>
        <option value="PERMISSION_REVOKED">Install permission revoked</option>
      </select>
      <button className="btn" onClick={reportProblem}>Report install problem</button>
    </div>
    {reportMsg && <p className="muted" style={{fontSize:12}}>{reportMsg}</p>}
    <p className="muted">Work-scope monitoring only. You can view collected data in Privacy & Data (Phase 5).</p>
  </div>;
}
