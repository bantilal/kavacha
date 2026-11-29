import { useEffect, useState } from 'react';
import { X, ShieldAlert } from 'lucide-react';
import { useAdminNotifications } from '../../hooks/useAdminNotifications';

/** Global toast for newly-created security alerts (WebSocket with polling fallback). */
export function LiveToast() {
  const { latest, connected, usingPolling } = useAdminNotifications();
  const [visible, setVisible] = useState<string | null>(null);

  useEffect(() => {
    if (!latest) return;
    setVisible(latest.id);
    const timer = window.setTimeout(() => setVisible(null), 9000);
    return () => window.clearTimeout(timer);
  }, [latest]);

  if (!latest || visible !== latest.id) return null;
  return (
    <div role="status" style={{ position: 'fixed', right: 20, bottom: 20, zIndex: 1000, maxWidth: 360,
      background: '#111827', color: '#fff', padding: '14px 16px', borderRadius: 8, boxShadow: '0 8px 30px rgba(0,0,0,.35)' }}>
      <div className="row" style={{ justifyContent: 'space-between', gap: 12 }}>
        <div className="row" style={{ gap: 8 }}>
          <ShieldAlert size={18} color={latest.severity === 'HIGH' || latest.severity === 'CRITICAL' ? '#f87171' : '#fbbf24'} />
          <strong>New security alert</strong>
        </div>
        <button className="btn" style={{ padding: '2px 8px' }} aria-label="Dismiss" onClick={() => setVisible(null)}><X size={14} /></button>
      </div>
      <div style={{ marginTop: 8, fontSize: 13 }}>{latest.alert_type}</div>
      <div className="muted" style={{ fontSize: 12, marginTop: 6 }}>
        {connected ? 'Live' : usingPolling ? 'Polling' : 'Connecting'} · {new Date(latest.created_at).toLocaleTimeString()}
      </div>
    </div>
  );
}
