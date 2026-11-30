import { useCallback, useEffect, useState } from 'react';
import { APP_PACKAGE_ID, APP_VERSION_CODE, api, describeApiError, getToken } from '../api';
import AppUpdate from '../plugins/appUpdate';
import type { AppUpdateInfo } from '../types';

interface DownloadResponse {
  download_url: string;
  sha256: string;
  version_code: number;
  expires_in: number;
}

function updateHeaders(token: string) {
  return {
    Authorization: `Bearer ${token}`,
    'X-App-Version-Code': String(APP_VERSION_CODE),
    'X-App-Package': APP_PACKAGE_ID,
  };
}

/** Device-authenticated update check and user-confirmed install flow (Phase 6). */
export function useAppUpdate() {
  const [update, setUpdate] = useState<AppUpdateInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [installing, setInstalling] = useState(false);
  const [installMessage, setInstallMessage] = useState('');

  const refresh = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const token = await getToken('device_access');
      const response = await api.get<AppUpdateInfo>('/app/updates/check/', { headers: updateHeaders(token || '') });
      setUpdate(response.data);
    } catch (e) {
      setError(describeApiError(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let alive = true;
    void (async () => {
      await refresh();
      if (!alive) return;
    })();
    return () => { alive = false; };
  }, [refresh]);

  const install = useCallback(async () => {
    setInstalling(true);
    setInstallMessage('');
    try {
      const token = await getToken('device_access');
      const response = await api.post<DownloadResponse>('/app/updates/download/', {}, { headers: updateHeaders(token || '') });
      const { download_url, sha256 } = response.data;
      if (!download_url || !sha256) throw new Error('Server did not return a verified download.');
      const result = await AppUpdate.prepareInstall({ url: download_url, sha256 });
      setInstallMessage(result.status === 'permission_required'
        ? 'Allow Kavach to install apps in Android settings, then tap Download & install again.'
        : 'Android installer opened. Complete the installation in the system screen; Kavach never installs silently.');
    } catch (e) {
      setInstallMessage(describeApiError(e) || 'Could not prepare the update on this device.');
    } finally {
      setInstalling(false);
    }
  }, []);

  return { update, loading, error, refresh, install, installing, installMessage };
}
