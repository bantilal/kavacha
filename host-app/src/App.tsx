import { useEffect, useState, type ReactNode } from 'react';
import { Routes, Route, Navigate, useLocation } from 'react-router-dom';
import InviteScreen from './screens/InviteScreen';
import OtpScreen from './screens/OtpScreen';
import PendingScreen from './screens/PendingScreen';
import HomeScreen from './screens/HomeScreen';
import AccessRevokedScreen from './screens/AccessRevokedScreen';
import StartupErrorScreen from './screens/StartupErrorScreen';
import type { StartupResult } from './startup';

export default function App({ startup }: { startup: StartupResult }){
  const [devMode,setDevMode]=useState(false);
  const loc=useLocation();
  useEffect(()=>{
    const st:any = loc.state || {};
    if (st.dev_mode || st.dev_otp) setDevMode(true);
  },[loc.state]);

  const shell = (children: ReactNode) => <div className="app">
    <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:12}}>
      <div style={{fontWeight:700}}>Kavach</div>
      {devMode && <span style={{fontSize:12,background:'#f59e0b',color:'#111',padding:'2px 8px',borderRadius:4}}>DEV</span>}
    </div>
    {children}
  </div>;

  if (startup.state === 'error') return shell(<StartupErrorScreen message={startup.message} />);
  if (startup.state === 'revoked') return shell(<AccessRevokedScreen message={startup.message} />);

  const initial = startup.state === 'pending' ? '/pending' : startup.state === 'home' ? '/home' : '/';
  return shell(<Routes>
    <Route path="/" element={startup.state === 'invite' ? <InviteScreen/> : <Navigate to={initial} replace/>}/>
    <Route path="/otp" element={<OtpScreen/>}/>
    <Route path="/pending" element={<PendingScreen/>}/>
    <Route path="/home" element={<HomeScreen/>}/>
    <Route path="*" element={<Navigate to={initial} replace/>}/>
  </Routes>);
}
