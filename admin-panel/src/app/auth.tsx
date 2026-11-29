import { createContext, useContext, useEffect, useState } from 'react';
import type { User } from '../types';
import * as authApi from '../services/auth';
import { tokenStore } from '../services/api';

type AuthCtx = { user: User|null; loading: boolean; login: (e:string,p:string)=>Promise<void>; logout: ()=>Promise<void>; };
const Ctx = createContext<AuthCtx>(null!);
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User|null>(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => { (async () => {
    if (!tokenStore.getRefresh()) { setLoading(false); return; }
    try { setUser(await authApi.me()); } catch { tokenStore.clear(); } finally { setLoading(false); }
  })(); }, []);
  const login = async (e:string,p:string) => { setUser(await authApi.login(e,p)); };
  const logout = async () => { await authApi.logout(); setUser(null); };
  return <Ctx.Provider value={{user,loading,login,logout}}>{children}</Ctx.Provider>;
}
// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => useContext(Ctx);
