import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { Paginated, AppRelease } from '../../types';

export default function ReleasesPage() {
  const qc = useQueryClient();
  const [channel, setChannel] = useState<'development'|'staging'|'production'>('development');
  const [file, setFile] = useState<File|null>(null);
  const [notes, setNotes] = useState('');
  const [mandatory, setMandatory] = useState(false);
  const relQ = useQuery({ queryKey:['releases',channel], queryFn: async()=> (await api.get<Paginated<AppRelease>>('/admin/releases/', {params:{channel}})).data });
  const uploadM = useMutation({ mutationFn: async()=> {
    const fd = new FormData();
    if (!file) throw new Error('No file');
    fd.append('file', file); fd.append('channel', channel); fd.append('release_notes', notes); fd.append('is_mandatory', String(mandatory));
    return (await api.post('/admin/releases/', fd, { headers:{'Content-Type':'multipart/form-data'} })).data as AppRelease;
  }, onSuccess: ()=>{ setFile(null); setNotes(''); qc.invalidateQueries({queryKey:['releases']}); }});
  const publishM = useMutation({ mutationFn: async(id:string)=> (await api.post(`/admin/releases/${id}/publish/`)).data, onSuccess:()=>qc.invalidateQueries({queryKey:['releases']}) });
  const rollbackM = useMutation({ mutationFn: async(id:string)=> (await api.post(`/admin/releases/${id}/rollback/`)).data, onSuccess:()=>qc.invalidateQueries({queryKey:['releases']}) });
  return <div className="page">
    <h1 className="page-title">App releases</h1><p className="page-sub">Upload, validate, publish and roll back APKs per channel.</p>
    <div className="grid4" style={{marginBottom:16}}>
      {['Drafts','Published','Rolled back','Channel'].map((l,i)=> <div key={l} className="card" style={{padding:16}}><div className="muted" style={{fontSize:12}}>{l}</div><div style={{fontSize:24,fontWeight:700}}>{i===3?channel:relQ.data?.results.filter(r=> i===0?r.status==='DRAFT':i===1?r.status==='PUBLISHED':r.status==='ROLLED_BACK').length ?? '-'}</div></div>)}
    </div>
    <div className="card" style={{padding:16, marginBottom:16}}>
      <h3 style={{marginTop:0}}>Upload and validate</h3>
      <div className="row" style={{flexWrap:'wrap'}}>
        <select className="select" style={{maxWidth:180}} value={channel} onChange={e=>setChannel(e.target.value as 'development'|'staging'|'production')}><option value="development">development</option><option value="staging">staging</option><option value="production">production</option></select>
        <input type="file" accept=".apk" onChange={e=>setFile(e.target.files?.[0]||null)} />
        <label style={{fontSize:13}}><input type="checkbox" checked={mandatory} onChange={e=>setMandatory(e.target.checked)} /> Mandatory</label>
      </div>
      <textarea className="input" style={{marginTop:10,minHeight:70}} placeholder="Release notes" value={notes} onChange={e=>setNotes(e.target.value)} />
      <div className="row" style={{marginTop:10}}><button className="btn btn-primary" disabled={!file||uploadM.isPending} onClick={()=>uploadM.mutate()}>{uploadM.isPending?'Uploading...':'Upload APK'}</button></div>
      {uploadM.error && <div style={{color:'var(--danger)',marginTop:8}}>{String((uploadM.error as {response?:{data?:{detail?:string}}})?.response?.data?.detail || 'Upload failed')}</div>}
      {uploadM.isSuccess && <div style={{color:'var(--success)',marginTop:8}}>Upload validated and saved as DRAFT.</div>}
    </div>
    <div className="card">
      <div style={{padding:12,borderBottom:'1px solid var(--line)'}} className="row">{(['development','staging','production'] as const).map(c=> <button key={c} className="btn" style={{background:c===channel?'var(--primary-soft)':'#fff'}} onClick={()=>setChannel(c)}>{c}</button>)}</div>
      {relQ.isLoading && <div style={{padding:24}}>Loading...</div>}
      {relQ.error && <div style={{padding:24,color:'var(--danger)'}}>Failed to load releases.</div>}
      {relQ.data && <table className="table"><thead><tr><th>Version</th><th>Package</th><th>Status</th><th>SHA-256</th><th>Mandatory</th><th>Actions</th></tr></thead><tbody>
        {relQ.data.results.map(r=> <tr key={r.id}><td>{r.version_name}<div className="muted" style={{fontSize:12}}>code {r.version_code}</div></td><td style={{fontSize:12}}>{r.package_name}</td><td><span className={`badge ${r.status==='PUBLISHED'?'badge-active':r.status==='DRAFT'?'badge-pending':'badge-suspended'}`}>{r.status}</span></td><td style={{fontSize:11,maxWidth:180,overflow:'hidden',textOverflow:'ellipsis'}}>{r.sha256}</td><td>{r.is_mandatory?'Yes':'No'}</td><td className="row"><button className="btn" onClick={()=>publishM.mutate(r.id)} disabled={r.status==='PUBLISHED'}>Publish</button><button className="btn btn-danger" onClick={()=>rollbackM.mutate(r.id)} disabled={r.status!=='PUBLISHED'}>Rollback</button></td></tr>)}
      </tbody></table>}
      {relQ.data && relQ.data.results.length===0 && <div style={{padding:24}} className="muted">No releases in this channel.</div>}
    </div>
  </div>;
}
