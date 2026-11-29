import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { api, getToken, setToken } from '../api';
import Enrollment from '../plugins/enrollment';

export default function OtpScreen(){
  const nav=useNavigate();
  const loc=useLocation();
  const [code,setCode]=useState('');
  const [msg,setMsg]=useState('Enter the OTP sent to your registered contact.');
  const [err,setErr]=useState('');
  const [devOtp,setDevOtp]=useState<string|null>(null);
  const [devMode,setDevMode]=useState(false);
  useEffect(()=>{ const st:any = loc.state || {}; if(st.dev_otp){ setDevOtp(String(st.dev_otp)); setDevMode(true); } },[loc.state]);
  const verify = async ()=>{
    setErr('');
    try{
      const token = await getToken('invite_token'); const installation_id = await getToken('installation_id');
      await api.post('/enrollment/otp/verify/', {token, installation_id, code});
      setMsg('OTP verified. Signing device challenge...');
      const ch = await api.post('/enrollment/challenge/', {token, installation_id});
      const sig = await Enrollment.signNonce({nonce: ch.data.nonce});
      const comp = await api.post('/enrollment/complete/', {token, installation_id, nonce: ch.data.nonce, signature: sig.signature});
      if(comp.data.device_tokens?.access){
        await setToken('device_access', comp.data.device_tokens.access);
        await setToken('device_refresh', comp.data.device_tokens.refresh);
        nav('/home');
      } else {
        nav('/pending');
      }
    }catch(e:any){ setErr(e?.response?.data?.detail || 'Verification failed.'); }
  };
  const resend = async ()=>{
    setErr('');
    try{
      const token=await getToken('invite_token'); const installation_id=await getToken('installation_id');
      const r = await api.post('/enrollment/otp/send/',{token,installation_id});
      setMsg('OTP resent to registered contact.');
      if (r.data?.dev_otp) { setDevOtp(String(r.data.dev_otp)); setDevMode(true); }
      else { setDevOtp(null); setDevMode(false); }
    }
    catch(e:any){ setErr(e?.response?.data?.detail || 'Could not resend OTP.'); }
  };
  return <div className="card">
    <h2>Verify OTP {devMode && <span style={{fontSize:12, background:'#f59e0b', color:'#111', padding:'2px 6px', borderRadius:4, marginLeft:8}}>DEV</span>}</h2>
    <p className="muted">{msg}</p>
    <input className="input" value={code} onChange={e=>setCode(e.target.value.replace(/\D/g,'').slice(0,6))} placeholder="6-digit OTP" />
    {devOtp && <div style={{background:'#fef3c7', border:'1px solid #f59e0b', color:'#78350f', padding:12, borderRadius:8, margin:'10px 0'}}>
      <div style={{fontWeight:700}}>DEV MODE - your one-time code: {devOtp}</div>
      <button className="btn" style={{marginTop:8}} onClick={()=>setCode(devOtp)}>Fill</button>
    </div>}
    <div className="row"><button className="btn btn-primary" onClick={verify} disabled={code.length!==6}>Verify</button><button className="btn" onClick={resend}>Resend</button></div>
    {err && <p style={{color:'var(--danger)'}}>{err}</p>}
  </div>;
}
