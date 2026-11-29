import { useState } from 'react';
import { reEnrol, retryStartup } from '../startup';

interface Props { message: string; }

export default function StartupErrorScreen({ message }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  return <div className="card">
    <h2>Could not start Kavach</h2>
    <div className="banner banner-warn" role="alert">{message}</div>
    <div className="row" style={{ marginTop: 12 }}>
      <button className="btn btn-primary" onClick={retryStartup} disabled={busy}>Retry</button>
      <button className="btn" disabled={busy} onClick={async () => {
        setBusy(true); setError('');
        try { await reEnrol(); } catch (e) { setError(e instanceof Error ? e.message : 'Could not clear local data.'); setBusy(false); }
      }}>Re-enrol (clear local data)</button>
    </div>
    {busy && <p className="muted">Clearing local data...</p>}
    {error && <p style={{ color: 'var(--danger)' }}>{error}</p>}
  </div>;
}
