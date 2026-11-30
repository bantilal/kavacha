import { registerPlugin } from '@capacitor/core';

export interface UpdatePrepareResult {
  status: 'installer_opened' | 'permission_required';
  sha256: string;
}

export interface AppUpdatePlugin {
  /** Downloads a server-authorised APK, verifies its hash and opens the visible installer. */
  prepareInstall(options: { url: string; sha256: string }): Promise<UpdatePrepareResult>;
}

const AppUpdate = registerPlugin<AppUpdatePlugin>('AppUpdate');
export default AppUpdate;
