import { api, getToken, setToken } from '../api';

const QUEUE_KEY = 'phase4_offline_queue';
const MAX_QUEUE = 100;
const QUEUEABLE = new Set(['event', 'heartbeat']);

export interface QueuedReport {
  kind: 'event' | 'heartbeat';
  path: string;
  body: Record<string, unknown>;
  queued_at: string;
}

export type SendResult = 'sent' | 'queued' | 'rejected';

async function readQueue(): Promise<QueuedReport[]> {
  const raw = await getToken(QUEUE_KEY);
  if (!raw) return [];
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((x): x is QueuedReport => !!x && typeof x === 'object' &&
      QUEUEABLE.has(String((x as QueuedReport).kind))).slice(-MAX_QUEUE);
  } catch {
    return [];
  }
}

async function writeQueue(items: QueuedReport[]): Promise<void> {
  await setToken(QUEUE_KEY, JSON.stringify(items.slice(-MAX_QUEUE)));
}

async function enqueue(item: Omit<QueuedReport, 'queued_at'>): Promise<void> {
  const items = await readQueue();
  await writeQueue([...items, { ...item, queued_at: new Date().toISOString() }]);
}

function statusOf(e: unknown): number | undefined {
  const status = (e as { response?: { status?: number } })?.response?.status;
  return typeof status === 'number' ? status : undefined;
}

function isNetworkFailure(e: unknown): boolean {
  const err = e as { response?: unknown; request?: unknown };
  return !err?.response && !!err?.request;
}

/** Send a device-authenticated report; queue only on network failure, never on a server rejection. */
export async function sendReport(path: string, body: Record<string, unknown>, kind: QueuedReport['kind']): Promise<SendResult> {
  const token = await getToken('device_access');
  if (!token) {
    await enqueue({ kind, path, body });
    return 'queued';
  }
  try {
    await api.post(path, body, { headers: { Authorization: `Bearer ${token}` } });
    return 'sent';
  } catch (e) {
    const status = statusOf(e);
    if (isNetworkFailure(e) || status === 503 || status === 504) {
      await enqueue({ kind, path, body });
      return 'queued';
    }
    return 'rejected'; // 400/401/403/404/429: do not replay invalid or throttled requests blindly
  }
}

/** Drain the offline queue in order; stop on network failure so ordering is preserved. */
export async function flushQueue(): Promise<number> {
  const items = await readQueue();
  if (!items.length) return 0;
  const token = await getToken('device_access');
  if (!token) return 0;
  const remaining: QueuedReport[] = [];
  let sent = 0;
  for (const item of items) {
    try {
      await api.post(item.path, item.body, { headers: { Authorization: `Bearer ${token}` } });
      sent += 1;
    } catch (e) {
      const status = statusOf(e);
      if (status && status < 500) continue; // permanently rejected: drop it rather than loop forever
      remaining.push(item);
      break; // network/5xx: keep this and everything after it for the next attempt
    }
  }
  await writeQueue(remaining);
  return sent;
}

export async function queuedCount(): Promise<number> {
  return (await readQueue()).length;
}

/** User-initiated install problem report; never inferred from hidden OS checks. */
export async function reportInstallError(code: string, message: string): Promise<SendResult> {
  return sendReport('/devices/events/', {
    event_type: 'INSTALL_ERROR',
    metadata: { error_code: code.slice(0, 100), message: message.slice(0, 200) },
  }, 'event');
}

/** First open is reported by the device; the server alone infers FIRST_LAUNCH. */
export async function reportAppOpened(): Promise<SendResult> {
  return sendReport('/devices/events/', { event_type: 'APP_OPENED', metadata: {} }, 'event');
}
