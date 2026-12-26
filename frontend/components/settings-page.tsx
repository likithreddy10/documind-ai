'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { AccountShell } from './account-shell';
import { useUser, useUpdateUser } from './auth-guard';
import { api, json } from '@/lib/api';
import type { User } from '@/lib/types';

export function SettingsPage() {
  const user = useUser(), updateUser = useUpdateUser(), router = useRouter();
  const [name,setName] = useState(user?.name || ''), [old,setOld] = useState(''), [next,setNext] = useState(''), [del,setDel] = useState('');
  const [message,setMessage] = useState(''), [error,setError] = useState(''), [busy,setBusy] = useState(false);
  async function run(path: string, method: string, body: unknown, success: string) {
    setBusy(true); setError(''); setMessage('');
    try { await api(path,{method,body:json(body)}); setMessage(success); return true; }
    catch(e) {setError((e as Error).message); return false;} finally {setBusy(false);}
  }
  async function saveProfile() {
    setBusy(true); setError(''); setMessage('');
    try { const updated = await api<User>('/api/settings',{method:'PATCH',body:json({name})});
      updateUser?.(updated); setName(updated.name); setMessage('Profile updated.');
    } catch(e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  return <AccountShell active="settings"><div className="eyebrow">Account workspace</div><div className="page-heading"><div><h1>Account settings.</h1><p>Manage your profile and security.</p></div></div>
    {error && <div className="notice error" role="alert">{error}</div>}{message && <div className="notice success" role="status">{message}</div>}
    <div className="settings-grid"><form className="data-panel form-stack" onSubmit={e=>{e.preventDefault();void saveProfile();}}><h2>Profile</h2>
      <label>Full name<input required minLength={2} maxLength={120} value={name} onChange={e=>setName(e.target.value)}/></label><label>Email address<input value={user?.email||''} disabled/></label><button className="primary-button" disabled={busy}>Save profile</button></form>
      <form className="data-panel form-stack" onSubmit={e=>{e.preventDefault();void run('/api/settings/password','POST',{current_password:old,new_password:next},'Password updated.').then(ok=>{if(ok){setOld('');setNext('');}});}}><h2>Change password</h2>
      <label>Current password<input type="password" required autoComplete="current-password" value={old} onChange={e=>setOld(e.target.value)}/></label><label>New password<input type="password" required minLength={10} maxLength={128} autoComplete="new-password" value={next} onChange={e=>setNext(e.target.value)}/></label><button className="primary-button" disabled={busy}>Update password</button></form>
      <form className="data-panel form-stack" onSubmit={e=>{e.preventDefault();if(confirm('Permanently delete your account, documents and conversations?')) void run('/api/settings','DELETE',{password:del},'Account deleted.').then(ok=>{if(ok) router.replace('/login');});}}><h2>Delete account</h2><p className="muted">This permanently removes your documents and conversations.</p>
      <label>Confirm password<input type="password" required autoComplete="current-password" value={del} onChange={e=>setDel(e.target.value)}/></label><button className="danger-button" disabled={busy}>Delete account</button></form></div></AccountShell>;
}
