import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, getToken, setToken } from '../api';
import Enrollment from '../plugins/enrollment';

export default function PendingScreen(){
  const nav=useNavigate();
  const [msg,setMsg]=useState('Awaiting admin approval. This screen checks automatically.');
  useEffect(()=>{
    let alive=true;
    const tick = async ()=>{
      try{
        const access=await getToken('device_access');
        if(access){ if(alive) nav('/home'); return; }
        const token = await getToken('invite_token');
        const installation_id = await getToken('installation_id');
        if(!token || !installation_id) return;
        const ch = await api.post('/enrollment/challenge/', {token, installation_id});
        const sig = await Enrollment.signNonce({nonce: ch.data.nonce});
        const claim = await api.post('/enrollment/claim-credentials/', {token, installation_id, nonce: ch.data.nonce, signature: sig.signature});
        if (claim.data?.status === 'ACTIVE' && claim.data?.device_tokens?.access) {
          await setToken('device_access', claim.data.device_tokens.access);
          await setToken('device_refresh', claim.data.device_tokens.refresh);
          if(alive) nav('/home');
          return;
        }
        if (claim.data?.status === 'PENDING') { if(alive) setMsg('Awaiting admin approval. This screen checks automatically.'); }
      }catch{ /* ignore transient errors */ }
    };
    tick();
    const t = setInterval(tick, 12000);
    return ()=>{ alive=false; clearInterval(t); };
  },[nav]);
  return <div className="card"><h2>Awaiting approval</h2><p className="muted">{msg}</p><div className="banner banner-warn">BYOD/company-policy devices may require admin approval before activation.</div></div>;
}
