import { api, clearAllLocalData, describeApiError, getToken } from './api';

export type StartupState = 'invite' | 'pending' | 'home' | 'revoked' | 'error';
export interface StartupResult { state: StartupState; message: string; }
export const STARTUP_TIMEOUT_MS = 8000;

const bootStartedAt = Date.now();
/** DEBUG-only [startup] trace: step, result and elapsed milliseconds. */
export function startupLog(step: string, result: string): void {
  if (!import.meta.env.DEBUG) return;
  console.log(`[startup] step=${step} result=${result} ms=${Date.now() - bootStartedAt}`);
}

async function resolvePersistedState(): Promise<StartupResult> {
  const access = await getToken('device_access');
  if (!access) {
    const installationId = await getToken('installation_id');
    const inviteToken = await getToken('invite_token');
    if (installationId && inviteToken) {
      startupLog('state', 'pending-resume-polling');
      return { state: 'pending', message: 'Resuming the approval check.' };
    }
    startupLog('state', 'invite');
    return { state: 'invite', message: 'No enrollment found.' };
  }
  try {
    const response = await api.get('/devices/status/', { headers: { Authorization: `Bearer ${access}` } });
    const status = String(response.data?.assignment_status || '');
    if (['REVOKED', 'REJECTED', 'SUSPENDED', 'VERIFICATION_FAILED'].includes(status)) {
      startupLog('state', `revoked:${status}`);
      return { state: 'revoked', message: `Access revoked (${status}).` };
    }
    startupLog('state', 'home');
    return { state: 'home', message: 'Approved device.' };
  } catch (e: unknown) {
    const httpStatus = (e as { response?: { status?: number } })?.response?.status;
    if (httpStatus === 401 || httpStatus === 403) {
      startupLog('state', `revoked:${httpStatus}`);
      return { state: 'revoked', message: 'Your device credentials are no longer valid.' };
    }
    throw new Error(describeApiError(e));
  }
}

export async function resolveStartup(): Promise<StartupResult> {
  startupLog('begin', 'ok');
  try {
    const result = await resolvePersistedState();
    startupLog('resolve', result.state);
    return result;
  } catch (e: unknown) {
    const message = e instanceof Error ? e.message : String(e);
    startupLog('resolve', `error:${message}`);
    return { state: 'error', message };
  }
}

export function retryStartup(): void {
  window.location.reload();
}

export async function reEnrol(): Promise<void> {
  await clearAllLocalData();
  window.location.reload();
}
