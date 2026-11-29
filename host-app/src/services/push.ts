export type PushStatus = 'skipped-no-config' | 'deferred-to-production';

function configured(): boolean {
  return import.meta.env.VITE_FCM_ENABLED === 'true' && Boolean(import.meta.env.VITE_FCM_SENDER_ID);
}

/**
 * Phase 4 intentionally skips FCM token work when no config is present:
 * no notification permission prompt, no token read, no token sent or logged.
 * A configured app still defers delivery to the production/Docker phase.
 */
export async function registerPushTokenIfConfigured(): Promise<PushStatus> {
  if (!configured()) return 'skipped-no-config';
  // Future phase: @capacitor/push-notifications -> explicit consent -> token -> POST /devices/push-token/.
  return 'deferred-to-production';
}
