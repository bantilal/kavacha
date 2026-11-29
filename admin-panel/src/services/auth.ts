import { api, tokenStore } from './api';
import type { User } from '../types';

export async function login(email: string, password: string) {
  const { data } = await api.post('/auth/login/', { email, password });
  tokenStore.setAccess(data.access);
  tokenStore.setRefresh(data.refresh);
  return data.user as User;
}
export async function logout() {
  const refresh = tokenStore.getRefresh();
  try { if (refresh) await api.post('/auth/logout/', { refresh }); } finally { tokenStore.clear(); }
}
export async function me() { const { data } = await api.get<User>('/auth/me/'); return data; }
