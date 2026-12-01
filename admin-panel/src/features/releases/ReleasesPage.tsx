import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import { useAuth } from '../../app/auth';
import type { Paginated, AppRelease, UpdateStatusRow } from '../../types';

type Channel = 'development' | 'staging' | 'production';
const CHANNELS: Channel[] = ['development', 'staging', 'production'];

function PolicyControls({ release, canManage, onSave, pending }: {
  release: AppRelease;
  canManage: boolean;
  onSave: (id: string, mandatory: boolean, minimum: number | null) => void;
  pending: boolean;
}) {
  const [mandatory, setMandatory] = useState(release.is_mandatory);
  const [minimum, setMinimum] = useState(release.minimum_supported_version == null ? '' : String(release.minimum_supported_version));
  if (!canManage) return <span className="muted">Read only</span>;
  return <form className="row" style={{ gap: 6 }} onSubmit={e => {
    e.preventDefault();
    onSave(release.id, mandatory, minimum.trim() === '' ? null : Number(minimum));
  }}>
    <label style={{ fontSize: 12, whiteSpace: 'nowrap' }}><input type="checkbox" checked={mandatory} onChange={e => setMandatory(e.target.checked)} /> Mandatory</label>
    <input className="input" style={{ width: 74 }} type="number" min={0} placeholder="min code" aria-label={`Minimum supported version for ${release.version_name}`} value={minimum} onChange={e => setMinimum(e.target.value)} />
    <button className="btn" type="submit" disabled={pending || (mandatory === release.is_mandatory && minimum === (release.minimum_supported_version == null ? '' : String(release.minimum_supported_version)))}>Save</button>
  </form>;
}

export default function ReleasesPage() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const canManage = user?.role === 'SUPER_ADMIN' || user?.role === 'ORG_ADMIN';
  const [channel, setChannel] = useState<Channel>('development');
  const [file, setFile] = useState<File | null>(null);
  const [notes, setNotes] = useState('');
  const [mandatory, setMandatory] = useState(false);
  const relQ = useQuery({ queryKey: ['releases', channel], queryFn: async () => (await api.get<Paginated<AppRelease>>('/admin/releases/', { params: { channel } })).data });
  const adoptionQ = useQuery({ queryKey: ['update-status'], queryFn: async () => (await api.get<{ results: UpdateStatusRow[] }>('/admin/updates/status/')).data });

  const uploadM = useMutation({
    mutationFn: async () => {
      const fd = new FormData();
      if (!file) throw new Error('No file');
      fd.append('file', file); fd.append('channel', channel); fd.append('release_notes', notes); fd.append('is_mandatory', String(mandatory));
      return (await api.post('/admin/releases/', fd, { headers: { 'Content-Type': 'multipart/form-data' } })).data as AppRelease;
    },
    onSuccess: () => { setFile(null); setNotes(''); qc.invalidateQueries({ queryKey: ['releases'] }); },
  });
  const publishM = useMutation({ mutationFn: async (id: string) => (await api.post(`/admin/releases/${id}/publish/`)).data, onSuccess: () => qc.invalidateQueries({ queryKey: ['releases'] }) });
  const rollbackM = useMutation({ mutationFn: async (id: string) => (await api.post(`/admin/releases/${id}/rollback/`)).data, onSuccess: () => qc.invalidateQueries({ queryKey: ['releases'] }) });
  const policyM = useMutation({
    mutationFn: async (v: { id: string; mandatory: boolean; minimum: number | null }) =>
      (await api.post(`/admin/releases/${v.id}/update_policy/`, { is_mandatory: v.mandatory, minimum_supported_version: v.minimum })).data as AppRelease,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['releases'] }); qc.invalidateQueries({ queryKey: ['update-status'] }); },
  });

  const adoptionFor = (c: Channel, versionCode: number) => (adoptionQ.data?.results || []).filter(r => r.channel === c && r.latest_version_code === versionCode);
  const errorText = (e: unknown, fallback: string) => String((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || (e as Error)?.message || fallback);

  return <div className="page">
    <h1 className="page-title">App releases</h1><p className="page-sub">Upload, validate, publish and roll back APKs per channel. Adoption comes from real device events.</p>
    <div className="grid4" style={{ marginBottom: 16 }}>
      {['Drafts', 'Published', 'Rolled back', 'Channel'].map((l, i) => <div key={l} className="card" style={{ padding: 16 }}><div className="muted" style={{ fontSize: 12 }}>{l}</div><div style={{ fontSize: 24, fontWeight: 700 }}>{i === 3 ? channel : relQ.data?.results.filter(r => i === 0 ? r.status === 'DRAFT' : i === 1 ? r.status === 'PUBLISHED' : r.status === 'ROLLED_BACK').length ?? '-'}</div></div>)}
    </div>
    <div className="card" style={{ padding: 16, marginBottom: 16 }}>
      <h3 style={{ marginTop: 0 }}>Upload and validate</h3>
      {!canManage && <p className="muted">Read-only role: upload and policy changes are disabled.</p>}
      <div className="row" style={{ flexWrap: 'wrap' }}>
        <select className="select" style={{ maxWidth: 180 }} value={channel} onChange={e => setChannel(e.target.value as Channel)} disabled={!canManage}>{CHANNELS.map(c => <option key={c} value={c}>{c}</option>)}</select>
        <input type="file" accept=".apk" disabled={!canManage} onChange={e => setFile(e.target.files?.[0] || null)} />
        <label style={{ fontSize: 13 }}><input type="checkbox" checked={mandatory} disabled={!canManage} onChange={e => setMandatory(e.target.checked)} /> Mandatory</label>
      </div>
      <textarea className="input" style={{ marginTop: 10, minHeight: 70 }} placeholder="Release notes" disabled={!canManage} value={notes} onChange={e => setNotes(e.target.value)} />
      <div className="row" style={{ marginTop: 10 }}><button className="btn btn-primary" disabled={!canManage || !file || uploadM.isPending} onClick={() => uploadM.mutate()}>{uploadM.isPending ? 'Uploading...' : 'Upload APK'}</button></div>
      {uploadM.error && <div style={{ color: 'var(--danger)', marginTop: 8 }}>{errorText(uploadM.error, 'Upload failed')}</div>}
      {uploadM.isSuccess && <div style={{ color: 'var(--success)', marginTop: 8 }}>Upload validated and saved as DRAFT.</div>}
    </div>
    <div className="card">
      <div style={{ padding: 12, borderBottom: '1px solid var(--line)' }} className="row">{CHANNELS.map(c => <button key={c} className="btn" style={{ background: c === channel ? 'var(--primary-soft)' : '#fff' }} onClick={() => setChannel(c)}>{c}</button>)}</div>
      {relQ.isLoading && <div style={{ padding: 24 }}>Loading...</div>}
      {relQ.error && <div style={{ padding: 24, color: 'var(--danger)' }}>Failed to load releases. Please refresh.</div>}
      {relQ.data && <table className="table"><thead><tr><th>Version</th><th>Package</th><th>Status</th><th>SHA-256</th><th>Adoption (this release)</th><th>Update policy (audited)</th><th>Actions</th></tr></thead><tbody>
        {relQ.data.results.map(r => {
          const rows = adoptionFor(r.channel, r.version_code);
          return <tr key={r.id}>
            <td>{r.version_name}<div className="muted" style={{ fontSize: 12 }}>code {r.version_code}</div></td>
            <td style={{ fontSize: 12 }}>{r.package_name}</td>
            <td><span className={`badge ${r.status === 'PUBLISHED' ? 'badge-active' : r.status === 'DRAFT' ? 'badge-pending' : 'badge-suspended'}`}>{r.status}</span></td>
            <td style={{ fontSize: 11, maxWidth: 180, overflow: 'hidden', textOverflow: 'ellipsis' }}>{r.sha256}</td>
            <td>
              {adoptionQ.isLoading ? <span className="muted">Loading…</span> : adoptionQ.error ? <span style={{ color: 'var(--danger)' }}>Unavailable</span> : rows.length === 0 ? <span className="muted">No devices on this version</span> : <div style={{ fontSize: 12 }}>
                <div>{rows.filter(x => x.update_status === 'Installed').length} installed · {rows.filter(x => x.update_status === 'Update available').length} pending · {rows.filter(x => x.update_status === 'Downloaded').length} downloaded · {rows.filter(x => x.update_status === 'Failed').length} failed</div>
                <div className="muted">{rows.filter(x => x.update_available).length} update due</div>
              </div>}
            </td>
            <td><PolicyControls key={`${r.id}-${r.is_mandatory}-${r.minimum_supported_version}`} release={r} canManage={canManage} pending={policyM.isPending} onSave={(id, mandatoryFlag, minimum) => policyM.mutate({ id, mandatory: mandatoryFlag, minimum })} /></td>
            <td className="row"><button className="btn" disabled={!canManage || r.status === 'PUBLISHED'} onClick={() => publishM.mutate(r.id)}>Publish</button><button className="btn btn-danger" disabled={!canManage || r.status !== 'PUBLISHED'} onClick={() => rollbackM.mutate(r.id)}>Rollback</button></td>
          </tr>;
        })}
      </tbody></table>}
      {relQ.data && relQ.data.results.length === 0 && <div style={{ padding: 24 }} className="muted">No releases in this channel.</div>}
      {policyM.error && <div style={{ padding: 12, color: 'var(--danger)' }}>{errorText(policyM.error, 'Could not save update policy.')}</div>}
      {(publishM.error || rollbackM.error) && <div style={{ padding: 12, color: 'var(--danger)' }}>{errorText(publishM.error || rollbackM.error, 'Release action failed.')}</div>}
    </div>
  </div>;
}
