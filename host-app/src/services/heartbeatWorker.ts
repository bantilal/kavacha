import { flushQueue, sendReport } from './reporting';

const INTERVAL_MS = 15 * 60 * 1000;
const VERSION_CODE = 1;

/** Periodic, work-scope-only heartbeat. No camera/mic/screen capture and no OS permission requests. */
export function startHeartbeatWorker(): () => void {
  let stopped = false;

  const tick = async (): Promise<void> => {
    if (stopped) return;
    await sendReport('/devices/heartbeat/', {
      version_code: VERSION_CODE,
      os_version: '',
      device_model: '',
      network_type: navigator.onLine ? 'online' : 'offline',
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
