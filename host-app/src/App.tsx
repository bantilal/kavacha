import { useEffect, useState } from 'react';
import { Routes, Route, Navigate, useLocation } from 'react-router-dom';
import InviteScreen from './screens/InviteScreen';
import OtpScreen from './screens/OtpScreen';
import PendingScreen from './screens/PendingScreen';
import HomeScreen from './screens/HomeScreen';
export default function App(){
  const [devMode,setDevMode]=useState(false);
  const loc=useLocation();
  useEffect(()=>{
    const st:any = loc.state || {};
    if (st.dev_mode || st.dev_otp) setDevMode(true);
  },[loc.state]);
  return <div className="app">
    <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:12}}>
      <div style={{fontWeight:700}}>Kavach</div>
      {devMode && <span style={{fontSize:12,background:'#f59e0b',color:'#111',padding:'2px 8px',borderRadius:4}}>DEV</span>}
    </div>
    <Routes>
      <Route path="/" element={<InviteScreen/>}/>
      <Route path="/otp" element={<OtpScreen/>}/>
      <Route path="/pending" element={<PendingScreen/>}/>
      <Route path="/home" element={<HomeScreen/>}/>
      <Route path="*" element={<Navigate to="/" replace/>}/>
    </Routes>
  </div>;
}
