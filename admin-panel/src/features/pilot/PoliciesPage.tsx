import { useQuery } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { PilotReadiness } from '../../types';

export default function PoliciesPage() {
  const q = useQuery({
    queryKey: ['pilot-policies'],
    queryFn: async () => (await api.get<PilotReadiness>('/admin/pilot/readiness/')).data,
  });

  return <div className="page">
    <h1 className="page-title">Policies</h1>
    <p className="page-sub">Server-controlled consent versions, collection scope and retention. Values come from the backend; none are guessed in the browser.</p>

    {q.isLoading && <div className="card" style={{ padding: 24 }}>Loading policies…</div>}
    {q.error && <div className="card" style={{ padding: 24, color: 'var(--danger)' }}>Failed to load policies. <button className="btn" onClick={() => void q.refetch()}>Retry</button></div>}
    {q.data && <div className="card" style={{ marginTop: 12 }}>
      <table className="table"><thead><tr><th>Policy</th><th>Value</th></tr></thead><tbody>
        {Object.entries(q.data.policies).map(([key, value]) => <tr key={key}>
          <td><code>{key}</code></td><td>{String(value)}</td>
        </tr>)}
      </tbody></table>
      <div style={{ padding: 12 }} className="muted">No policy here permits screen, camera, microphone, keystroke, message, contact or location capture. Remote-assist recording is always disabled.</div>
    </div>}
  </div>;
}
