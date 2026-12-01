import { X } from 'lucide-react';
import type { AppUpdateInfo } from '../types';

interface Props {
  update: AppUpdateInfo;
  installing: boolean;
  message: string;
  onInstall: () => void;
  onClose: () => void;
}

const formatBytes = (value: number | null): string => {
  if (!value) return 'size not reported';
  return `${(value / 1024 / 1024).toFixed(1)} MB`;
};

/** Explicit, user-initiated update dialog. Never auto-starts an install. */
export default function UpdateDialog({ update, installing, message, onInstall, onClose }: Props) {
  return <div role="presentation" style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.45)', display: 'grid', placeItems: 'center', padding: 16, zIndex: 50 }}>
    <div className="card" role="dialog" aria-modal="true" aria-labelledby="update-title" style={{ width: 'min(460px, 100%)', padding: 20 }}>
      <div className="row" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 id="update-title" style={{ margin: 0 }}>Update available</h2>
        <button className="btn" aria-label="Close update dialog" onClick={onClose} disabled={installing}><X size={16} /></button>
      </div>
      <p style={{ marginBottom: 6 }}>
        Version {update.latest_version || update.latest_version_code} · {formatBytes(update.file_size)}
        {update.mandatory && <span className="badge badge-suspended" style={{ marginLeft: 8 }}>Required</span>}
      </p>
      {update.release_notes && <div className="banner" role="note"><strong>What's new</strong><div style={{ whiteSpace: 'pre-wrap', marginTop: 6 }}>{update.release_notes}</div></div>}
      <p className="muted" style={{ fontSize: 12, marginTop: 12 }}>
        Kavach will verify the APK checksum, then open the Android installer. You must confirm the install in the system screen. Kavach cannot install packages silently or bypass Android permissions.
      </p>
      {update.sha256 && <p className="muted" style={{ fontSize: 11, wordBreak: 'break-all' }}>SHA-256: {update.sha256}</p>}
      {message && <div className="banner banner-warn" role="status" style={{ marginTop: 10 }}>{message}</div>}
      <div className="row" style={{ marginTop: 16, justifyContent: 'flex-end' }}>
        {!update.mandatory && <button className="btn" onClick={onClose} disabled={installing}>Later</button>}
        <button className="btn btn-primary" onClick={onInstall} disabled={installing}>{installing ? 'Preparing…' : 'Download & install'}</button>
      </div>
    </div>
  </div>;
}
