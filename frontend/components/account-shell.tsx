'use client';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { LayoutDashboard, LogOut, Settings } from 'lucide-react';
import { Brand } from './brand';
import { api } from '@/lib/api';
import { useUser } from './auth-guard';
export function AccountShell({children, active}: {children: React.ReactNode; active:'dashboard'|'settings'}) {
  const router = useRouter(), user = useUser();
  async function logout() { try { await api('/api/auth/logout',{method:'POST'}); router.replace('/login'); } catch { location.reload(); } }
  return <div className="account-page"><header className="account-nav"><Link href="/dashboard"><Brand/></Link><nav>
    <Link className={active==='dashboard'?'active':''} href="/dashboard"><LayoutDashboard size={17}/> Dashboard</Link>
    <Link className={active==='settings'?'active':''} href="/settings"><Settings size={17}/> Settings</Link>
    <button onClick={()=>void logout()}><LogOut size={17}/> <span>Log out</span></button></nav><span className="avatar">{user?.name[0]?.toUpperCase()}</span></header>
    <main className="account-content">{children}</main></div>;
}
