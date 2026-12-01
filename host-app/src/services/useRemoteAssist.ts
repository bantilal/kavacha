import { useCallback, useEffect, useRef, useState } from 'react';
import { api, describeApiError, getToken } from '../api';
import RemoteAssist from '../plugins/remoteAssist';
import type { ActiveAssistSession, AssistProviderInfo, PendingAssistSession } from '../types';

interface PendingResponse { session: PendingAssistSession | null; provider: AssistProviderInfo }
interface ActiveResponse { session: ActiveAssistSession | null; provider: AssistProviderInfo }
interface ConsentResponse {
  id: string;
  status: 'ACTIVE' | 'DECLINED' | 'FAILED' | 'EXPIRED';
  active_mode?: 'VIEW_ONLY' | 'CONTROL';
  provider?: string;
  provider_room?: string;
  expires_at?: string | null;
  recording_enabled?: false;
  note?: string;
}

function authHeaders(token: string) { return { Authorization: `Bearer ${token}` }; }

/** Device-side consent, visible indicator and Stop control for remote assist. */
export function useRemoteAssist() {
  const [pending, setPending] = useState<PendingAssistSession | null>(null);
  const [active, setActive] = useState<ActiveAssistSession | null>(null);
  const [provider, setProvider] = useState<AssistProviderInfo | null>(null);
  const [accessibilityEnabled, setAccessibilityEnabled] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const activeIndicatorRef = useRef<string | null>(null);

  const refresh = useCallback(async () => {
    setError('');
    try {
      const token = await getToken('device_access');
      const headers = authHeaders(token || '');
      const [pendingRes, activeRes, accessibility] = await Promise.all([
        api.get<PendingResponse>('/devices/remote-assist/pending/', { headers }),
        api.get<ActiveResponse>('/devices/remote-assist/active/', { headers }),
        RemoteAssist.isAccessibilityEnabled().catch(() => ({ enabled: false })),
      ]);
      setPending(pendingRes.data.session);
      setActive(activeRes.data.session);
      setProvider(activeRes.data.provider || pendingRes.data.provider);
      setAccessibilityEnabled(accessibility.enabled === true);
      const current = activeRes.data.session;
      if (current && activeIndicatorRef.current !== current.id) {
        activeIndicatorRef.current = current.id;
        void RemoteAssist.showIndicator({ mode: current.active_mode, expiresAt: current.expires_at })
          .catch(() => undefined);
      } else if (!current && activeIndicatorRef.current) {
        activeIndicatorRef.current = null;
        void RemoteAssist.hideIndicator().catch(() => undefined);
      }
    } catch (e) {
      setError(describeApiError(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => { void refresh(); }, 5000);
    return () => {
      window.clearInterval(timer);
      void RemoteAssist.hideIndicator().catch(() => undefined);
    };
  }, [refresh]);

  const respond = useCallback(async (accept: boolean, mode: 'VIEW_ONLY' | 'CONTROL', accessibilityConsent: boolean) => {
    if (!pending) return;
    setBusy(true);
    setMessage('');
    try {
      const token = await getToken('device_access');
      const body: Record<string, unknown> = {
        session_id: pending.id,
        consent: accept,
        consent_version: pending.consent_version,
        mode,
      };
      if (mode === 'CONTROL') {
        body.accessibility_consent = accessibilityConsent;
        body.accessibility_enabled = accessibilityEnabled;
      }
      const response = await api.post<ConsentResponse>('/devices/remote-assist/consent/', body, { headers: authHeaders(token || '') });
      if (response.data.status === 'ACTIVE') {
        setActive({
          id: response.data.id,
          active_mode: response.data.active_mode || 'VIEW_ONLY',
          started_at: new Date().toISOString(),
          expires_at: response.data.expires_at || null,
          provider: response.data.provider || 'mock-signaling',
          provider_room: response.data.provider_room || '',
          recording_enabled: false,
          note: response.data.note || 'No screen, camera, microphone or audio is captured.',
        });
        setPending(null);
        setMessage('Session started. A visible indicator is active; Stop is available below.');
      } else {
        setPending(null);
        setMessage(accept ? 'This session cannot start.' : 'You declined the support request.');
      }
      await refresh();
    } catch (e) {
      setMessage(describeApiError(e));
    } finally {
      setBusy(false);
    }
  }, [pending, accessibilityEnabled, refresh]);

  const stop = useCallback(async () => {
    if (!active) return;
    setBusy(true);
    setMessage('');
    try {
      const token = await getToken('device_access');
      await api.post('/devices/remote-assist/stop/', { session_id: active.id, reason: 'Stopped by employee' },
        { headers: authHeaders(token || '') });
      activeIndicatorRef.current = null;
      setActive(null);
      await RemoteAssist.hideIndicator().catch(() => undefined);
      setMessage('Support session stopped. The visible indicator has been removed.');
      await refresh();
    } catch (e) {
      setMessage(describeApiError(e));
    } finally {
      setBusy(false);
    }
  }, [active, refresh]);

  const openAccessibilitySettings = useCallback(async () => {
    try {
      await RemoteAssist.openAccessibilitySettings();
      setMessage('Android Settings opened. Enable Kavach Assist yourself, then tap Check status.');
    } catch {
      setMessage('Accessibility settings are unavailable on this device.');
    }
  }, []);

  const checkAccessibility = useCallback(async () => {
    const status = await RemoteAssist.isAccessibilityEnabled().catch(() => ({ enabled: false }));
    setAccessibilityEnabled(status.enabled === true);
    setMessage(status.enabled ? 'Kavach Assist is enabled.' : 'Kavach Assist is not enabled yet.');
  }, []);

  return {
    pending, active, provider, accessibilityEnabled, loading, busy, error, message,
    refresh, respond, stop, openAccessibilitySettings, checkAccessibility, setMessage,
  };
}
