import { useEffect, useState } from 'react';
import type { useRemoteAssist } from '../services/useRemoteAssist';

type Assist = ReturnType<typeof useRemoteAssist>;

const fmt = (value?: string | null) => value ? new Date(value).toLocaleString() : 'Not reported';

/** Real device-side consent UI. There is deliberately no recording or capture option. */
export default function AssistPanel({ assist }: { assist: Assist }) {
  const [consented, setConsented] = useState(false);
  const [accessibilityConsent, setAccessibilityConsent] = useState(false);
  const pending = assist.pending;
  const active = assist.active;

  useEffect(() => {
    setConsented(false);
    setAccessibilityConsent(false);
  }, [pending?.id]);

  const control = pending?.requested_mode === 'CONTROL';
  const canApprove = Boolean(pending) && !assist.busy && consented && (!control || (accessibilityConsent && assist.accessibilityEnabled));

  return <div className="card">
    <h2>Remote assist</h2>
    <p className="muted">Support can begin only after you approve this exact session. Sessions are time-limited, always show a visible indicator, and have a Stop button. Kavach does not record, view your screen, use the camera/microphone or read messages, contacts or keystrokes.</p>

    {assist.provider && <div className={`banner ${assist.provider.real_media ? 'banner-warn' : 'banner-ok'}`} role="status">
      Signaling: <strong>{assist.provider.label}</strong> — {assist.provider.note}
    </div>}
    {assist.loading && <p className="muted">Checking for support requests…</p>}
    {assist.error && <div className="banner banner-warn" role="alert">Could not check remote assist: {assist.error}
      <div style={{ marginTop: 8 }}><button className="btn" onClick={() => void assist.refresh()}>Retry</button></div>
    </div>}
    {assist.message && <div className="banner banner-ok" role="status">{assist.message}</div>}

    {active && <div className="banner banner-warn" role="status" style={{ marginTop: 12 }}>
      <strong>Session active ({active.active_mode})</strong> · Provider: {active.provider} · Started {fmt(active.started_at)} · Expires {fmt(active.expires_at)}
      <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>{active.note}</div>
      <div style={{ marginTop: 8 }}><button className="btn btn-primary" disabled={assist.busy} onClick={() => void assist.stop()}>Stop session</button></div>
    </div>}

    {pending && !active && <div style={{ marginTop: 12 }}>
      <div className="banner banner-warn" role="note">
        <strong>Support request from {pending.requested_by}</strong>
        <div>Requested mode: {pending.requested_mode} · Duration: {pending.duration_minutes} minutes · Expires {fmt(pending.expires_at)}</div>
        <div>Reason: {pending.reason}</div>
      </div>
      <p className="muted" style={{ fontSize: 12 }}>Fresh consent version {pending.consent_version} is required for this session. Declining is always safe and immediately ends the request.</p>

      {control && <>
        <div className="banner banner-warn" role="note">CONTROL needs an extra, explicit Android accessibility opt-in. You must open Settings and enable <strong>Kavach Assist</strong> yourself; the app cannot enable it for you.</div>
        <div className="row" style={{ marginTop: 8 }}>
          <button className="btn" onClick={() => void assist.openAccessibilitySettings()}>Open accessibility settings</button>
          <button className="btn" disabled={assist.busy} onClick={() => void assist.checkAccessibility()}>Check status</button>
          <span className={assist.accessibilityEnabled ? 'badge badge-active' : 'badge badge-pending'}>
            {assist.accessibilityEnabled ? 'Kavach Assist enabled' : 'Not enabled'}
          </span>
        </div>
        <label className="muted" style={{ display: 'block', marginTop: 10, fontSize: 12 }}>
          <input type="checkbox" checked={accessibilityConsent} disabled={!assist.accessibilityEnabled}
            onChange={e => setAccessibilityConsent(e.target.checked)} /> I explicitly allow CONTROL for this one session and confirm I enabled Kavach Assist.
        </label>
      </>}

      <label className="muted" style={{ display: 'block', marginTop: 10, fontSize: 12 }}>
        <input type="checkbox" checked={consented} onChange={e => setConsented(e.target.checked)} /> I consent to this {pending.requested_mode} support session. It will end automatically at the time shown above.
      </label>
      <div className="row" style={{ marginTop: 12 }}>
        <button className="btn btn-primary" disabled={!canApprove}
          onClick={() => void assist.respond(true, pending.requested_mode, accessibilityConsent)}>Approve and start</button>
        <button className="btn" disabled={assist.busy} onClick={() => void assist.respond(false, pending.requested_mode, false)}>Decline</button>
      </div>
    </div>}

    {!assist.loading && !pending && !active && !assist.error && <div className="muted" style={{ padding: 24 }}>
      No support request is waiting. An administrator must first request assistance; approval happens here every time.
    </div>}
  </div>;
}
