import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';

// Access token in memory; refresh token in sessionStorage.
// Tradeoff: access token is lost on tab refresh (acceptable with silent refresh), refresh token in sessionStorage
// is vulnerable to XSS but cleared on tab close; HttpOnly cookie would be stronger but needs CSRF/backend cookie setup.
let accessToken: string | null = null;
export const tokenStore = {
  getAccess: () => accessToken,
  setAccess: (t: string | null) => { accessToken = t; },
  getRefresh: () => sessionStorage.getItem('refresh_token'),
  setRefresh: (t: string | null) => { if (t) sessionStorage.setItem('refresh_token', t); else sessionStorage.removeItem('refresh_token'); },
  clear: () => { accessToken = null; sessionStorage.removeItem('refresh_token'); }
};

export const api = axios.create({ baseURL: API_BASE_URL });

api.interceptors.request.use((config) => {
  const token = tokenStore.getAccess();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let refreshing: Promise<string | null> | null = null;
api.interceptors.response.use(r => r, async (error) => {
  const original = error.config;
  if (error.response?.status === 401 && !original._retry && !original.url?.includes('/auth/login/') && !original.url?.includes('/auth/refresh/')) {
    original._retry = true;
    const refresh = tokenStore.getRefresh();
    if (!refresh) { tokenStore.clear(); window.location.href = '/login'; return Promise.reject(error); }
    refreshing = refreshing || api.post('/auth/refresh/', { refresh }).then(res => {
      tokenStore.setAccess(res.data.access);
      if (res.data.refresh) tokenStore.setRefresh(res.data.refresh);
      return res.data.access as string;
    }).catch(() => { tokenStore.clear(); window.location.href = '/login'; return null; }).finally(() => { refreshing = null; });
    const newToken = await refreshing;
    if (newToken) { original.headers.Authorization = `Bearer ${newToken}`; return api(original); }
  }
  return Promise.reject(error);
});
