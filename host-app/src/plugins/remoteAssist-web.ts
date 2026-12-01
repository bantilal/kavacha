// Web fallback: no Android accessibility service or notification is available.
const openAccessibilitySettings = async (): Promise<void> => {
  throw new Error('Accessibility settings are only available in the Android app.');
};
const isAccessibilityEnabled = async (): Promise<{ enabled: boolean }> => ({ enabled: false });
const showIndicator = async (): Promise<{ shown: boolean; permissionRequired: boolean }> => ({ shown: false, permissionRequired: false });
const hideIndicator = async (): Promise<void> => undefined;

export default { openAccessibilitySettings, isAccessibilityEnabled, showIndicator, hideIndicator };
