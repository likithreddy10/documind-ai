'use client';
import { createContext, useContext, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { api } from '@/lib/api';
import type { User } from '@/lib/types';

const Context = createContext<User | null>(null);
const UpdateContext = createContext<((user: User) => void) | null>(null);
export function useUser() { return useContext(Context); }
export function useUpdateUser() { return useContext(UpdateContext); }
export function AuthGuard({children}: {children: React.ReactNode}) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    api<User>('/api/auth/me').then(setUser).catch(err => {
      if (err.message.includes('sign in')) router.replace('/login');
      else setError(err.message);
    });
  }, [router]);
  if (error) return <div className="center-screen"><div className="notice error">{error} <button onClick={() => location.reload()}>Retry</button></div></div>;
  if (!user) return <div className="center-screen"><span className="spinner"/> Opening workspace…</div>;
  return <Context.Provider value={user}><UpdateContext.Provider value={setUser}>{children}</UpdateContext.Provider></Context.Provider>;
}
