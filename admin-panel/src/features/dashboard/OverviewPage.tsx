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
  return <div className="page">
    <h1 className="page-title">Overview</h1>
    <p className="page-sub">Workspace health and onboarding status.</p>
    {isLoading && <div className="card" style={{padding:24}}>Loading dashboard...</div>}
    {error && <div className="card" style={{padding:24,color:'var(--danger)'}}>Failed to load dashboard.</div>}
    {data && <>
      <div className="grid4">
        {cards.map(c => <div key={c.label} className="card" style={{padding:20}}><div className="muted" style={{fontSize:12}}>{c.label}</div><div style={{fontSize:30,fontWeight:700,marginTop:8}}>{c.value}</div></div>)}
      </div>
      <div className="card" style={{padding:24, marginTop:16}}><h3 style={{marginTop:0}}>Alerts</h3><p className="muted" style={{marginBottom:0}}>{data.alerts === 0 ? 'No active alerts. Security events will appear here in later phases.' : `${data.alerts} alerts`}</p></div>
    </>}
  </div>;
}
