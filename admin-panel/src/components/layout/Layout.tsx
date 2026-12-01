import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { LayoutDashboard, Users, Smartphone, Mail, Package, Send, Activity, Shield, Video, ScrollText, Settings, Database, Lock, LogOut } from 'lucide-react';
import { useAuth } from '../../app/auth';
import { LiveToast } from '../ui/LiveToast';
import './layout.css';

const nav = [
  { group:'WORKSPACE', items:[
    {to:'/overview', label:'Overview', icon:LayoutDashboard},
    {to:'/employees', label:'Employees', icon:Users},
    {to:'/devices', label:'Devices', icon:Smartphone},
    {to:'/enrollment', label:'Enrollment', icon:Mail},
  ]},
  { group:'APP MANAGEMENT', items:[
    {to:'/releases', label:'App releases', icon:Package},
    {to:'/distribution', label:'Distribution', icon:Send},
  ]},
  { group:'OPERATIONS', items:[
    {to:'/monitoring', label:'Monitoring', icon:Activity},
    {to:'/mdm', label:'MDM', icon:Lock},
    {to:'/security', label:'Security centre', icon:Shield},
    {to:'/remote-assist', label:'Remote assist', icon:Video},
    {to:'/audit-logs', label:'Audit logs', icon:ScrollText},
    {to:'/pilot-readiness', label:'Pilot readiness', icon:Shield},
  ]},
  { group:'PREFERENCES', items:[
    {to:'/privacy', label:'Privacy & data', icon:Database},
    {to:'/roles', label:'Roles', icon:Settings},
    {to:'/integrations', label:'Integrations', icon:Settings},
  ]},
];

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const onLogout = async () => { await logout(); navigate('/login'); };
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark">K</div><div><div className="brand-name">Kavach</div><div className="brand-sub">Admin portal</div></div></div>
        <nav className="nav">
          {nav.map(g => <div key={g.group} className="nav-group"><div className="nav-group-label">{g.group}</div>{g.items.map(it => {
            const Icon = it.icon;
            // Auditors get read-only pages backed by IsAuditorOrAdminRead/CanReadPilot.
            if (user?.role === 'AUDITOR' && !['/overview','/audit-logs','/pilot-readiness','/roles','/integrations'].includes(it.to)) return null;
            return <NavLink key={it.to} to={it.to} className={({isActive})=> 'nav-item' + (isActive?' active':'')}><Icon size={16}/><span>{it.label}</span></NavLink>;
          })}</div>)}
        </nav>
        <div className="sidebar-foot">
          <div className="user-box"><div className="avatar">{user?.email?.[0]?.toUpperCase()||'U'}</div><div style={{minWidth:0}}><div className="user-email">{user?.email}</div><div className="user-role">{user?.role}</div></div></div>
          <button className="nav-item logout" onClick={onLogout}><LogOut size={16}/> <span>Sign out</span></button>
        </div>
      </aside>
      <main className="main"><Outlet /></main>
      <LiveToast />
    </div>
  );
}
