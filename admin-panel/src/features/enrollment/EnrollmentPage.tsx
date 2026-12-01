import { useState } from 'react';
import axios from 'axios';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { Paginated, EnrollmentInvitation } from '../../types';

const serverMessage = (e: unknown, fallback: string): string => {
  if (axios.isAxiosError(e)) {
    const data = e.response?.data as { detail?: string } | string | undefined;
    if (data && typeof data === 'object' && data.detail) return data.detail;
    if (typeof data === 'string' && data) return data;
  }
  return fallback;
};

const regenDisabledReason = (status: string): string => {
  if (status === 'USED') return 'Already redeemed: regeneration is not allowed. Create a new invitation instead.';
  if (status === 'REVOKED') return 'Revoked: regeneration is not allowed. Create a new invitation instead.';
  return '';
};

const invitationNote = (i: EnrollmentInvitation): string => {
  if (i.status === 'USED') return `Redeemed${i.redeemed_at ? ` ${new Date(i.redeemed_at).toLocaleString()}` : ''}. Regeneration is not allowed; create a new invitation instead.`;
  if (i.status === 'REVOKED') return `Revoked${i.revoked_at ? ` ${new Date(i.revoked_at).toLocaleString()}` : ''}. Regeneration is not allowed; create a new invitation instead.`;
  if (i.status === 'EXPIRED') return 'Expired. Regeneration resets the expiry to 72 hours.';
  return '';
};

export default function EnrollmentPage() {
  const qc = useQueryClient();
  const [assignmentId, setAssignmentId] = useState('');
  const [expiry, setExpiry] = useState('72');
  const [created, setCreated] = useState<EnrollmentInvitation|null>(null);
  const [actionError, setActionError] = useState('');
  const invQ = useQuery({ queryKey:['invitations'], queryFn: async()=> (await api.get<Paginated<EnrollmentInvitation>>('/admin/enrollment-invitations/')).data });
  const asgQ = useQuery({ queryKey:['assignments-mini'], queryFn: async()=> (await api.get<{results:Array<{id:string;employee_name:string;employee_code:string;device_label:string}>}>('/admin/device-assignments/?page_size=100')).data });
  const createM = useMutation({ mutationFn: async()=> (await api.post('/admin/enrollment-invitations/', { assignment: assignmentId, expires_in_hours: Number(expiry) })).data as EnrollmentInvitation, onSuccess: (d)=>{ setActionError(''); setCreated(d); qc.invalidateQueries({queryKey:['invitations']}); }, onError: (e)=>setActionError(`Create failed: ${serverMessage(e, 'Failed to create invitation.')}`) });
  const revokeM = useMutation({ mutationFn: async(id:string)=> (await api.post(`/admin/enrollment-invitations/${id}/revoke/`)).data, onSuccess: ()=>{ setActionError(''); qc.invalidateQueries({queryKey:['invitations']}); }, onError: (e)=>setActionError(`Revoke failed: ${serverMessage(e, 'Failed to revoke invitation.')}`) });
  const regenM = useMutation({ mutationFn: async(id:string)=> (await api.post(`/admin/enrollment-invitations/${id}/regenerate/`)).data as EnrollmentInvitation, onSuccess: (d)=>{ setActionError(''); setCreated(d); qc.invalidateQueries({queryKey:['invitations']}); }, onError: (e)=>setActionError(`Regenerate failed: ${serverMessage(e, 'Failed to regenerate invitation.')}`) });
  const copy = async (t:string)=>{ try { await navigator.clipboard.writeText(t); } catch { /* clipboard may be unavailable */ } };
  return <div className="page">
    <h1 className="page-title">Enrollment & Invitations</h1>
    <p className="page-sub">Create single-use, expiring invitation links. Raw token shown once.</p>
    {actionError && <div className="card" role="alert" style={{padding:12, marginBottom:16, color:'var(--danger)', borderColor:'var(--danger)'}}>{actionError}</div>}
    {created?.invite_url && <div className="card" style={{padding:16, marginBottom:16, borderColor:'#f59e0b'}}>
      <strong>Invitation created (shown once)</strong>
      <div style={{fontSize:12, color:'var(--muted)', margin:'6px 0'}}>{created.warning}</div>
      <div style={{wordBreak:'break-all', fontSize:13, background:'#f8fafc', padding:10, borderRadius:8}}>{created.invite_url}</div>
      <div className="row" style={{marginTop:10}}>
        <button className="btn" onClick={()=>copy(created.invite_url!)}>Copy link</button>
        <a className="btn" href={`mailto:?subject=Kavach%20Enrollment&body=${encodeURIComponent(created.invite_url!)}`}>Email</a>
      </div>
    </div>}
    <div className="card" style={{padding:16, marginBottom:16}}>
      <div className="row" style={{flexWrap:'wrap'}}>
        <select className="select" style={{maxWidth:360}} value={assignmentId} onChange={e=>setAssignmentId(e.target.value)}>
          <option value="">{asgQ.isLoading ? 'Loading assignments...' : asgQ.error ? 'Could not load assignments' : asgQ.data?.results?.length ? 'Select assignment...' : 'No assignments available'}</option>
          {asgQ.data?.results?.map((a)=> <option key={a.id} value={a.id}>{a.employee_name} ({a.employee_code}) - {a.device_label}</option>)}
        </select>
        <select className="select" style={{maxWidth:140}} value={expiry} onChange={e=>setExpiry(e.target.value)}><option value="24">24h</option><option value="72">72h</option><option value="168">7d</option></select>
        <button className="btn btn-primary" disabled={!assignmentId||createM.isPending} onClick={()=>createM.mutate()}>Create invitation</button>
      </div>
    </div>
    <div className="card">
      {invQ.isLoading && <div style={{padding:24}}>Loading...</div>}
      {invQ.error && <div style={{padding:24,color:'var(--danger)'}}>Failed to load invitations.</div>}
      {invQ.data && <table className="table"><thead><tr><th>Employee</th><th>Token tail</th><th>Expires</th><th>Status</th><th>Opened</th><th>Downloads</th><th>Actions</th></tr></thead><tbody>
        {invQ.data.results.map(i => <tr key={i.id}><td>{i.employee_name}<div className="muted" style={{fontSize:12}}>{i.employee_code}</div>{invitationNote(i) && <div className="muted" style={{fontSize:12,marginTop:4}}>{invitationNote(i)}</div>}</td><td><code>{i.token_tail||'-'}</code></td><td>{new Date(i.expires_at).toLocaleString()}</td><td><span className={`badge badge-${i.status.toLowerCase()==='active'?'pending':i.status.toLowerCase()==='used'?'active':'suspended'}`}>{i.status}</span></td><td>{i.link_opened_at?new Date(i.link_opened_at).toLocaleString():'-'}</td><td>{i.download_count}</td><td className="row"><span title={regenDisabledReason(i.status) || undefined}><button className="btn" disabled={!!regenDisabledReason(i.status) || regenM.isPending} onClick={()=>{ setActionError(''); regenM.mutate(i.id); }}>Regenerate</button></span><button className="btn btn-danger" disabled={revokeM.isPending} onClick={()=>{ setActionError(''); revokeM.mutate(i.id); }}>Revoke</button></td></tr>)}
      </tbody></table>}
      {invQ.data && invQ.data.results.length===0 && <div style={{padding:24}} className="muted">No invitations yet.</div>}
    </div>
  </div>;
}
