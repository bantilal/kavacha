import { useState } from 'react';
import { reEnrol } from '../startup';

interface Props { message: string; }

export default function AccessRevokedScreen({ message }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  return <div className="card">
    <h2>Access revoked</h2>
    <div className="banner banner-warn" role="alert">{message}</div>
    <p className="muted">This device is no longer approved for the work-scope program. Contact your organisation administrator if you believe this is a mistake. No local data is removed until you choose to re-enrol.</p>
    <button className="btn btn-primary" disabled={busy} onClick={async () => {
      setBusy(true); setError('');
      try { await reEnrol(); } catch (e) { setError(e instanceof Error ? e.message : 'Could not clear local data.'); setBusy(false); }
    }}>Re-enrol (clear local data)</button>
    {busy && <p className="muted">Clearing local data...</p>}
    {error && <p style={{ color: 'var(--danger)' }}>{error}</p>}
  </div>;
}
