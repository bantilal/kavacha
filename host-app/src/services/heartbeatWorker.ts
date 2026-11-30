import { APP_VERSION_CODE } from '../api';
import Monitoring from '../plugins/monitoring';
import { flushQueue, sendReport } from './reporting';

const INTERVAL_MS = 15 * 60 * 1000;

/** Work-scope-only heartbeat. No camera/mic/screen capture and no OS permission requests. */
export function startHeartbeatWorker(isPaused: () => boolean = () => false): () => void {
  let stopped = false;

  const tick = async (): Promise<void> => {
    if (stopped) return;
    // Phase 5: BYOD pause and consent are enforced here and again on the server.
    if (isPaused()) return;
    let diagnostics = { battery_pct: null as number | null, network_type: '', device_model: '', os_version: '' };
    try { diagnostics = await Monitoring.diagnostics(); } catch { /* web fallback or unavailable native plugin */ }
    await sendReport('/devices/heartbeat/', {
      version_code: APP_VERSION_CODE,
      os_version: diagnostics.os_version || '',
      device_model: diagnostics.device_model || '',
      battery_pct: diagnostics.battery_pct,
      network_type: diagnostics.network_type || (navigator.onLine ? 'online' : 'offline'),
      app_state: document.visibilityState === 'visible' ? 'FOREGROUND' : 'BACKGROUND',
    }, 'heartbeat');
    await flushQueue();
  };

  const onVisible = (): void => { if (document.visibilityState === 'visible') void tick(); };
  const onOnline = (): void => { void tick(); };

  document.addEventListener('visibilitychange', onVisible);
  window.addEventListener('online', onOnline);
  const timer = window.setInterval(() => { void tick(); }, INTERVAL_MS);
  void tick();

  return () => {
    stopped = true;
    window.clearInterval(timer);
    document.removeEventListener('visibilitychange', onVisible);
    window.removeEventListener('online', onOnline);
  };
}
