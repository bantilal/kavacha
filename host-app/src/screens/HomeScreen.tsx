import { useCallback, useEffect, useRef, useState } from 'react';
import { APP_BUILD_TIME, APP_VERSION, api, describeApiError, getToken } from '../api';
import { startHeartbeatWorker } from '../services/heartbeatWorker';
import { flushQueue, queuedCount, reportAppOpened, reportInstallError, type SendResult } from '../services/reporting';
import { registerPushTokenIfConfigured, type PushStatus } from '../services/push';
import { useAppUpdate } from '../services/useAppUpdate';
import { useMonitoring } from '../services/useMonitoring';
import { useRemoteAssist } from '../services/useRemoteAssist';
import UpdateDialog from '../components/UpdateDialog';
import PrivacyPanel from '../components/PrivacyPanel';
import AssistPanel from '../components/AssistPanel';
import { PRIVACY_NOTICE_VERSION } from '../components/PrivacyNotice';
import type { DeviceStatus } from '../types';

type Tab = 'home' | 'assist' | 'privacy' | 'updates' | 'help';
const TABS: { key: Tab; label: string }[] = [
  { key: 'home', label: 'Home' },
  { key: 'assist', label: 'Assist' },
  { key: 'privacy', label: 'Privacy & Data' },
  { key: 'updates', label: 'Updates' },
  { key: 'help', label: 'Help/About' },
];

const formatTime = (value: string | null | undefined): string =>
  value ? new Date(value).toLocaleString() : 'Not reported yet';

export default function HomeScreen() {
  const [tab, setTab] = useState<Tab>('home');
  const [status, setStatus] = useState<DeviceStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState('');
  const [queue, setQueue] = useState(0);
  const [push, setPush] = useState<PushStatus | null>(null);
  const [reportMsg, setReportMsg] = useState('');
  const [syncing, setSyncing] = useState(false);
  const [problemCode, setProblemCode] = useState('INSTALL_BLOCKED');
  const appUpdate = useAppUpdate();
  const monitoring = useMonitoring();
  const assist = useRemoteAssist();
  const pausedRef = useRef(false);
  pausedRef.current = monitoring.config?.paused === true;
  const [showUpdateDialog, setShowUpdateDialog] = useState(false);
  const [dismissedUpdateCode, setDismissedUpdateCode] = useState<number | null>(null);

  useEffect(() => {
    const code = appUpdate.update?.latest_version_code;
    if (appUpdate.update?.update_available && code != null && dismissedUpdateCode !== code) setShowUpdateDialog(true);
  }, [appUpdate.update, dismissedUpdateCode]);

  const loadStatus = useCallback(async () => {
    try {
      const token = await getToken('device_access');
      const response = await api.get('/devices/status/', { headers: { Authorization: `Bearer ${token}` } });
      setStatus(response.data as DeviceStatus);
      setErr('');
    } catch (e) {
      setErr(describeApiError(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let alive = true;
    const stop = startHeartbeatWorker(() => pausedRef.current);
    void (async () => {
      await loadStatus();
      try {
        await reportAppOpened(); // device report only; server infers FIRST_LAUNCH
        if (alive) setQueue(await queuedCount());
        if (alive) setPush(await registerPushTokenIfConfigured());
      } catch { /* reporting is best-effort; queue remains for the next heartbeat */ }
    })();
    return () => { alive = false; stop(); };
  }, [loadStatus]);

  const syncNow = async () => {
    setSyncing(true);
    setReportMsg('');
    try {
      const opened = await reportAppOpened();
      const sent = await flushQueue();
      setQueue(await queuedCount());
      await loadStatus();
      setReportMsg(opened === 'queued' || sent === 0 && !navigator.onLine
        ? `Offline: ${opened === 'queued' ? 'app-open report queued' : 'no queued items'}; ${sent} queued item(s) sent.`
        : `Sync complete: app-open ${opened}, ${sent} queued item(s) sent.`);
    } catch (e) {
      setReportMsg(`Sync failed: ${describeApiError(e)}`);
    } finally {
      setSyncing(false);
    }
  };

  const reportProblem = async () => {
    let result: SendResult = 'rejected';
    try { result = await reportInstallError(problemCode, 'Reported by device user'); }
    catch { /* keep the previous message */ }
    setReportMsg(result === 'sent' ? 'Report sent.' : result === 'queued' ? 'Queued until the server is reachable.' : 'Report could not be sent.');
    try { setQueue(await queuedCount()); } catch { /* ignore */ }
  };

  const pending = loading && !status;
  const offline = status?.is_offline === true || !navigator.onLine;
  const stateNotice = pending
    ? <p className="muted">Loading device status...</p>
    : err && !status
      ? <div className="banner banner-warn" role="alert">{err}<div style={{ marginTop: 8 }}><button className="btn" onClick={() => { setLoading(true); void loadStatus(); }}>Retry</button></div></div>
      : null;

  return <div className="home-shell">
    <div className="home-content">
      {offline && <div className="banner banner-warn" role="status">Offline: device reports are queued locally and sent when the server is reachable.</div>}
      {err && status && <div className="banner banner-warn" role="alert">Last status refresh failed: {err}</div>}
      {assist.active && <div className="banner banner-warn" role="status" aria-live="assertive"
        style={{ position: 'sticky', top: 0, zIndex: 20, boxShadow: '0 2px 8px rgba(0,0,0,.18)' }}>
        <strong>Remote assist active ({assist.active.active_mode})</strong> · {assist.active.provider} · visible indicator on
        <button className="btn btn-primary" style={{ marginLeft: 12 }} disabled={assist.busy}
          onClick={() => void assist.stop()}>Stop</button>
      </div>}

      {tab === 'home' && <div className="card">
        <h2>{status ? `Hello, ${status.employee_first_name || 'employee'}` : 'Kavach Device Status'}</h2>
        {status ? <p className="muted">{status.organization || 'Organisation not reported'} · Assignment: {status.assignment_status}</p> : null}
        {stateNotice}
        {status && <div className="banner banner-ok" role="status">
          Installation: {status.installation_active ? 'active' : 'not active'} · Verified: {status.is_verified ? 'yes' : 'no'}
        </div>}
        {status && <p className="muted" style={{ fontSize: 12, marginTop: 10 }}>
          Heartbeat every 15 minutes · Offline queue: {queue} · Push: {push === 'skipped-no-config' ? 'not configured' : push === 'deferred-to-production' ? 'deferred to production' : push ? push : 'checking'} · Last sync: {formatTime(status.last_sync_at)}
        </p>}
        {status && <div className="row" style={{ marginTop: 12 }}>
          <button className="btn btn-primary" disabled={syncing} onClick={() => void syncNow()}>{syncing ? 'Syncing...' : 'Sync now'}</button>
        </div>}
        {status && <div className="row" style={{ marginTop: 12 }}>
          <select className="input" aria-label="Problem type" value={problemCode} onChange={e => setProblemCode(e.target.value)}>
            <option value="INSTALL_BLOCKED">Install blocked</option>
            <option value="PERMISSION_REVOKED">Install permission revoked</option>
          </select>
          <button className="btn" onClick={() => void reportProblem()}>Report install problem</button>
        </div>}
        {reportMsg && <p className="muted" style={{ fontSize: 12 }}>{reportMsg}</p>}
      </div>}

      {tab === 'assist' && <AssistPanel assist={assist} />}

      {tab === 'privacy' && <PrivacyPanel
        status={status}
        queue={queue}
        config={monitoring.config}
        requests={monitoring.requests}
        loading={monitoring.loading}
        error={monitoring.error}
        busy={monitoring.busy}
        message={monitoring.message}
        onRefresh={() => void monitoring.refresh()}
        onPause={(paused, durationMinutes, reason) => void monitoring.setPaused(paused, durationMinutes, reason)}
        onRequest={(requestType, requestReason) => void monitoring.createRequest(requestType, requestReason)}
        onSyncUsage={monitoring.syncWorkUsage}
        onOpenUsageSettings={() => void monitoring.openUsageSettings()}
        onMessage={monitoring.setMessage}
      />}

      {tab === 'updates' && <div className="card">
        <h2>Updates</h2>
        {stateNotice}
        {status && <p>Installed: {status.installed_version_name || (status.installed_version_code ? `version code ${status.installed_version_code}` : 'Not reported yet')}</p>}
        {appUpdate.loading && <p className="muted">Checking your release channel…</p>}
        {appUpdate.error && <div className="banner banner-warn" role="alert">Update check failed: {appUpdate.error}<div style={{ marginTop: 8 }}><button className="btn" onClick={() => void appUpdate.refresh()}>Retry</button></div></div>}
        {appUpdate.update && !appUpdate.loading && <>
          <p>Latest published for your channel: {appUpdate.update.latest_version || (appUpdate.update.latest_version_code ? `version code ${appUpdate.update.latest_version_code}` : 'No release information available yet')}</p>
          {appUpdate.update.update_available
            ? <div className="banner banner-warn" role="status">
                {appUpdate.update.mandatory ? 'A required update is available.' : 'An update is available.'}
                {' '}Installation opens the Android installer and needs your confirmation.
              </div>
            : <p className="muted">No update is available for your channel.</p>}
          <p className="muted" style={{ fontSize: 12 }}>
            Metadata signature: {appUpdate.update.metadata_signature_status === 'signed' ? 'verified signature provided' : appUpdate.update.metadata_signature_status === 'skipped-no-key' ? 'not configured (development)' : appUpdate.update.metadata_signature_status}
          </p>
          <div className="row" style={{ marginTop: 12 }}>
            <button className="btn btn-primary" disabled={!appUpdate.update.update_available} onClick={() => setShowUpdateDialog(true)}>Review update</button>
            <button className="btn" disabled={appUpdate.loading} onClick={() => void appUpdate.refresh()}>Check again</button>
          </div>
        </>}
      </div>}

      {tab === 'help' && <div className="card">
        <h2>Help/About</h2>
        <p className="muted">For enrollment, approval or access issues, contact your organisation administrator. Re-enrolment is available from the startup error or access-revoked screen and clears only this app's local enrolment data.</p>
        <ul className="data-list">
          <li>App version: {APP_VERSION}</li>
          <li>Build time: {APP_BUILD_TIME}</li>
          <li>Privacy notice: v{PRIVACY_NOTICE_VERSION}</li>
          {status && <li>Device management: {status.device_management || 'Not reported'}</li>}
        </ul>
      </div>}
    </div>
    {showUpdateDialog && appUpdate.update?.update_available && <UpdateDialog
      update={appUpdate.update}
      installing={appUpdate.installing}
      message={appUpdate.installMessage}
      onInstall={() => void appUpdate.install()}
      onClose={() => {
        setShowUpdateDialog(false);
        setDismissedUpdateCode(appUpdate.update?.latest_version_code ?? null);
      }}
    />}
    <nav className="bottom-nav" aria-label="Home sections">
      {TABS.map(({ key, label }) => <button key={key} className={`tab-button${tab === key ? ' active' : ''}`}
        aria-current={tab === key ? 'page' : undefined} onClick={() => setTab(key)}>{label}</button>)}
    </nav>
  </div>;
}
