import axios from 'axios';
import { Preferences } from '@capacitor/preferences';
const baseURL = import.meta.env.VITE_API_BASE_URL || 'http://10.0.2.2:8000/api/v1';
export const api = axios.create({ baseURL });
export async function getToken(key:string){ const r = await Preferences.get({key}); return r.value; }
export async function setToken(key:string, value:string){ await Preferences.set({key,value}); }
export async function clearTokens(){ await Preferences.remove({key:'device_access'}); await Preferences.remove({key:'device_refresh'}); }
