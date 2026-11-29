import { useQuery } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { DashboardSummary } from '../../types';

export default function OverviewPage() {
  const { data, isLoading, error } = useQuery({ queryKey:['dashboard'], queryFn: async()=> (await api.get<DashboardSummary>('/admin/dashboard/summary/')).data });
  const cards = [
    { label:'Total employees', value:data?.total_employees },
    { label:'Active', value:data?.active_employees },
    { label:'Invited', value:data?.invited_employees },
    { label:'Pending approval', value:data?.pending_approval },
  ];
  const funnel = data ? [
    ['Invited', data.funnel.invited || 0],
    ['Link opened', data.funnel.link_opened || 0],
    ['Downloaded', data.funnel.downloaded || 0],
    ['Installed', data.funnel.installed || 0],
    ['Awaiting approval', data.funnel.awaiting_approval || 0],
    ['Active', data.funnel.active || 0],
    ['Offline', data.funnel.offline || 0],
  ] : [];
  const recent = data?.recent_activity ?? [];
  return <div className="page">
    <h1 className="page-title">Overview</h1>
    <p className="page-sub">Workspace health and onboarding status.</p>
    {isLoading && <div className="card" style={{padding:24}}>Loading dashboard...</div>}
    {error && <div className="card" style={{padding:24,color:'var(--danger)'}}>Failed to load dashboard. Please refresh.</div>}
    {data && <>
      <div className="grid4">
        {cards.map(c => <div key={c.label} className="card" style={{padding:20}}><div className="muted" style={{fontSize:12}}>{c.label}</div><div style={{fontSize:30,fontWeight:700,marginTop:8}}>{c.value}</div></div>)}
      </div>
      <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:16,marginTop:16}}>
        <div className="card" style={{padding:24}}><h3 style={{marginTop:0}}>Onboarding funnel</h3>
          {funnel.every(([,v])=>v===0) && <div className="muted">No onboarding activity yet.</div>}
          {funnel.map(([label,v]) => <div key={String(label)} style={{marginBottom:10}}>
            <div className="row" style={{justifyContent:'space-between',fontSize:13}}><span>{label}</span><strong>{v}</strong></div>
            <div style={{height:6,background:'var(--line)',borderRadius:6,overflow:'hidden'}}>
              <div style={{height:6,width:`${Math.min(100, data.total_employees ? (Number(v)/data.total_employees)*100 : 0)}%`,background:'#2563eb'}} />
            </div>
          </div>)}
        </div>
        <div className="card" style={{padding:24}}><h3 style={{marginTop:0}}>Recent activity</h3>
          {recent.length===0 && <div className="muted">No events recorded yet.</div>}
          {recent.map(a => <div key={a.id} style={{padding:'8px 0',borderBottom:'1px solid var(--line)',fontSize:13}}>
            <strong>{a.event_type}</strong> · {a.employee} <span className="muted">({a.employee_code})</span>
            <div className="muted" style={{fontSize:12}}>{a.created_at ? new Date(a.created_at).toLocaleString() : 'Time not reported'}</div>
          </div>)}
        </div>
      </div>
      <div className="card" style={{padding:24, marginTop:16}}><h3 style={{marginTop:0}}>Alerts</h3><p className="muted" style={{marginBottom:0}}>{data.alerts === 0 ? 'No active alerts. New alerts appear as live toasts.' : `${data.alerts} active alert(s) — see Security centre.`}</p></div>
    </>}
  </div>;
}
