import { useEffect, useRef, useState } from 'react';
import { api, tokenStore } from '../services/api';
import type { Paginated, SecurityAlert } from '../types';

export interface LiveAlert {
  id: string;
  alert_type: string;
  severity: string;
  details: Record<string, unknown>;
  created_at: string;
}

interface State {
  alerts: SecurityAlert[];
  latest: LiveAlert | null;
  connected: boolean;
  usingPolling: boolean;
}

function wsUrl(): string | null {
  const token = tokenStore.getAccess();
  if (!token) return null;
  const u = new URL(api.defaults.baseURL || 'http://127.0.0.1:8000/api/v1');
  u.pathname = '/ws/admin/notifications/';
  u.search = '';
  u.protocol = u.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${u.toString()}?token=${encodeURIComponent(token)}`;
}

/** Live alerts via WebSocket with auto-reconnect and polling fallback. */
export function useAdminNotifications(): State {
  const [state, setState] = useState<State>({ alerts: [], latest: null, connected: false, usingPolling: true });
  const seen = useRef<Set<string>>(new Set());

  useEffect(() => {
    let stopped = false;
    let socket: WebSocket | null = null;
    let reconnectTimer: number | undefined;
    let delay = 1000;

    const poll = async () => {
      try {
        const { data } = await api.get<Paginated<SecurityAlert>>('/admin/security/recent-alerts/');
        setState(s => ({ ...s, alerts: data.results, usingPolling: true }));
        const newest = data.results[0];
        if (newest && !seen.current.has(newest.id)) {
          seen.current.add(newest.id);
          setState(s => ({ ...s, latest: { id: newest.id, alert_type: newest.alert_type, severity: newest.severity, details: newest.details, created_at: newest.created_at } }));
        }
      } catch { /* polling is best-effort */ }
    };

    const connect = () => {
      const url = wsUrl();
      if (!url || stopped) return;
      try {
        socket = new WebSocket(url);
        socket.onopen = () => { delay = 1000; setState(s => ({ ...s, connected: true, usingPolling: false })); };
        socket.onmessage = (event) => {
          try {
            const msg = JSON.parse(event.data) as { type?: string; alert?: LiveAlert };
            if (msg.type === 'alert' && msg.alert) {
              const alert = msg.alert;
              seen.current.add(alert.id);
              setState(s => ({ ...s, latest: alert }));
              void poll();
            }
          } catch { /* ignore malformed frames */ }
        };
        socket.onclose = () => {
          setState(s => ({ ...s, connected: false, usingPolling: true }));
          void poll();
          if (!stopped) {
            reconnectTimer = window.setTimeout(connect, delay);
            delay = Math.min(delay * 2, 30000);
          }
        };
        socket.onerror = () => socket?.close();
      } catch {
        setState(s => ({ ...s, connected: false, usingPolling: true }));
        reconnectTimer = window.setTimeout(connect, delay);
      }
    };

    void poll();
    const pollTimer = window.setInterval(poll, 15000);
    connect();
    return () => {
      stopped = true;
      window.clearInterval(pollTimer);
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      socket?.close();
    };
  }, []);

  return state;
}
