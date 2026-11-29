import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, API_BASE_URL, APP_BUILD_TIME, describeApiError, setToken } from '../api';
import Enrollment from '../plugins/enrollment';

export default function InviteScreen(){
  const nav = useNavigate();
  const [token,setTokenInput]=useState('');
  const [status,setStatus]=useState('');
  const [err,setErr]=useState('');
  const [accepted,setAccepted]=useState(false);
  const [diag,setDiag]=useState('');
  const [diagErr,setDiagErr]=useState('');
  const testServer = async ()=>{
    setDiag('Testing...'); setDiagErr('');
    try {
      const base = API_BASE_URL.replace(/\/api\/v1\/?$/, '');
      const r = await api.get('/health/', { baseURL: base + '/api/v1' });
      setDiag(`OK ${r.status} ${JSON.stringify(r.data)}`);
    } catch(e: unknown) {
      const msg = describeApiError(e);
      if (import.meta.env.DEV) console.error('[health] failed', { baseURL: API_BASE_URL, err: e });
      setDiagErr(msg);
      setDiag('');
    }
  };
  const start = async ()=>{
    setErr(''); setStatus('Validating invitation...');
    try {
      const v = await api.get('/enrollment/invite/validate/', {params:{token}});
      setStatus(`Invitation valid for ${v.data.organization}. Generating device key...`);
      const kp = await Enrollment.generateKeyPair();
      const pkg = 'com.trackingsystem.kavach';
      const version = 1;
      const st = await api.post('/enrollment/start/', {token, app_package: pkg, version_code: version, public_key: kp.publicKeyPem});
      await setToken('invite_token', token);
      await setToken('installation_id', st.data.installation_id);
      await api.post('/enrollment/consent/', {token, installation_id: st.data.installation_id, policy_version:'1.0', scope:['device_status','app_version','approved_work_apps']});
      setStatus('Consent recorded. Sending OTP to your registered contact...');
      const otp = await api.post('/enrollment/otp/send/', {token, installation_id: st.data.installation_id});
      nav('/otp', { state: { dev_otp: otp.data?.dev_otp, dev_mode: otp.data?.dev_mode } });
    } catch(e: unknown){
      const msg = describeApiError(e);
      if (import.meta.env.DEV) console.error('[enroll/start] failed', { baseURL: API_BASE_URL, err: e });
      else console.error('[enroll/start] failed', { baseURL: API_BASE_URL, message: msg, status: (e as any)?.response?.status });
      setErr(msg);
      setStatus('');
    }
  };
  return <div className="card">
    <h1>Kavach Enrollment</h1>
    <p className="muted">Use the invitation link/token provided by your organization. This app collects only approved work-scope data. No hidden camera/mic/screen capture.</p>
    <div className="banner banner-warn"><strong>Privacy notice (placeholder)</strong><div className="muted">You will see what data is collected. Personal/BYOD data is limited to approved work apps. This notice needs legal review before pilot.</div></div>
    <label><input type="checkbox" checked={accepted} onChange={e=>setAccepted(e.target.checked)}/> I understand and accept the privacy notice.</label>
    <input className="input" placeholder="Paste invitation token" value={token} onChange={e=>setTokenInput(e.target.value.trim())} />
    <div className="row"><button className="btn btn-primary" onClick={start} disabled={!token || !accepted}>Continue</button></div>
    {status && <p className="muted">{status}</p>}
    {err && <p style={{color:'var(--danger)'}}>{err}</p>}
    {import.meta.env.DEV && <div style={{marginTop:16,padding:12,border:'1px dashed #94a3b8',borderRadius:8,fontSize:12}}>
      <div><strong>DEBUG</strong> build {APP_BUILD_TIME}</div>
      <div style={{wordBreak:'break-all'}}>API: {API_BASE_URL}</div>
      <div style={{wordBreak:'break-all'}}>Origin: {window.location.origin}</div>
      <div className="row" style={{marginTop:8}}><button className="btn" onClick={testServer}>Test server</button></div>
      {diag && <div style={{color:'green',marginTop:6}}>{diag}</div>}
      {diagErr && <div style={{color:'var(--danger)',marginTop:6}}>{diagErr}</div>}
    </div>}
  </div>;
}
