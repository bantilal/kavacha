import { registerPlugin } from '@capacitor/core';

export interface AccessibilityStatus { enabled: boolean }
export interface IndicatorResult { shown: boolean; permissionRequired: boolean }

export interface RemoteAssistPlugin {
  /** Opens Android Settings; the employee must toggle the service themselves. */
  openAccessibilitySettings(): Promise<void>;
  isAccessibilityEnabled(): Promise<AccessibilityStatus>;
  /** Shows a persistent visible indicator. No media capability is involved. */
  showIndicator(options: { mode: string; expiresAt?: string | null }): Promise<IndicatorResult>;
  hideIndicator(): Promise<void>;
}

const RemoteAssist = registerPlugin<RemoteAssistPlugin>('RemoteAssist');
export default RemoteAssist;
