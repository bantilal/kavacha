export const PRIVACY_NOTICE_VERSION = import.meta.env.VITE_MONITORING_NOTICE_VERSION || '1.0';

/** Real, reviewable notice. No hidden collection and no OS permission bypass. */
export default function PrivacyNotice({ compact = false }: { compact?: boolean }) {
  return <div className={compact ? '' : 'card'}>
    <p className="muted" style={{ fontSize: 12 }}>Notice version {PRIVACY_NOTICE_VERSION}. Effective for the Kavach pilot; production use requires legal sign-off of this version and the retention schedule.</p>
    <ul className="data-list">
      <li><strong>Collected on every enrolled device:</strong> device status, installed app version, enrollment/verification events and offline state. Server timestamps are authoritative.</li>
      <li><strong>Work-scope only on BYOD:</strong> daily foreground seconds for packages the administrator has explicitly approved. Personal app names, messages, contacts, photos, locations and keystrokes are not collected.</li>
      <li><strong>Company-owned devices:</strong> the administrator may see the same work-scope data and a MOCK management state. No real MDM command is performed until a reviewed provider is configured.</li>
      <li><strong>Remote assist:</strong> starts only after a fresh consent for each session. A visible indicator and Stop control remain available. CONTROL also requires you to enable the Android accessibility service yourself. There is no screen recording, camera, microphone or silent capture.</li>
      <li><strong>Your controls:</strong> BYOD employees can pause work monitoring for a bounded period. Export and deletion requests are available in Privacy &amp; Data; audit and event history are append-only and are not deleted.</li>
      <li><strong>Retention:</strong> heartbeat and work-usage samples are pruned on the server-controlled retention schedule. The current values are shown in the admin Policies page.</li>
    </ul>
    {!compact && <p className="muted" style={{ fontSize: 12 }}>Continuing means you accept this notice. Declining or stopping a consented action is always safe; the device can still be used for personal activity within the BYOD work scope.</p>}
  </div>;
}
