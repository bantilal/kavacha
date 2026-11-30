import axios from 'axios';
import { Preferences } from '@capacitor/preferences';

const baseURL = (import.meta.env.VITE_API_BASE_URL || 'http://10.0.2.2:8000/api/v1').replace(/\/$/, '');
export const API_BASE_URL = baseURL;
export const APP_BUILD_TIME = typeof __BUILD_TIME__ !== 'undefined' ? __BUILD_TIME__ : 'dev';
export const APP_VERSION = import.meta.env.VITE_APP_VERSION || '1.0.0';
export const APP_VERSION_CODE = Number(import.meta.env.VITE_APP_VERSION_CODE || 1);
export const APP_PACKAGE_ID = import.meta.env.VITE_APP_PACKAGE_ID || 'com.trackingsystem.kavach';
export const api = axios.create({ baseURL, timeout: 15000 });

export function describeApiError(e: unknown): string {
  const err = e as { response?: { status?: number; data?: { detail?: unknown } }; request?: unknown; message?: string; code?: string };
  const status = err?.response?.status;
  const detail = err?.response?.data?.detail;
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (status === 400) return 'Request rejected by server. Check the token and try again.';
  if (status === 403) return 'Access denied by server.';
  if (status === 404) return 'Invitation not found or expired.';
  if (status === 429) return 'Too many requests. Please wait and try again.';
  if (status && status >= 500) return `Server error (${status}). Check backend logs.`;
  if (err?.request && !err?.response) return `Cannot reach server at ${baseURL}. Check Wi-Fi/emulator network and backend.`;
  if (err?.message) return err.message;
  return 'Unexpected error while contacting server.';
}

export async function getToken(key:string){ const r = await Preferences.get({key}); return r.value; }
export async function setToken(key:string, value:string){ await Preferences.set({key,value}); }
export async function clearTokens(){
  await Preferences.remove({key:'device_access'});
  await Preferences.remove({key:'device_refresh'});
}

const LOCAL_KEYS = ['device_access','device_refresh','invite_token','installation_id','phase4_offline_queue'];
/** Re-enrol: remove only this app's local enrolment state. Never touches OS permissions or other apps. */
export async function clearAllLocalData(){
  for (const key of LOCAL_KEYS) await Preferences.remove({key});
}
