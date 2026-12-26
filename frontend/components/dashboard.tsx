'use client';
import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { ArrowRight, CloudUpload, FileText, MessageSquare, Plus, Trash2 } from 'lucide-react';
import { api, uploadFile } from '@/lib/api';
import type { Stats } from '@/lib/types';
import { AccountShell } from './account-shell';
import { useUser } from './auth-guard';

export function Dashboard() {
  const user = useUser(), input = useRef<HTMLInputElement>(null);
  const [stats, setStats] = useState<Stats|null>(null), [error, setError] = useState(''), [status, setStatus] = useState('');
  const load = () => api<Stats>('/api/dashboard/stats').then(setStats);
  useEffect(()=>{ load().catch(e=>setError(e.message)); }, []);
  async function upload(files: FileList) {
    setError('');
    for (const file of Array.from(files)) {
      if (!/\.(pdf|docx|pptx|png|jpe?g|webp)$/i.test(file.name) || file.size>20*1024*1024) {setError('Choose a supported file up to 20 MB.'); continue;}
      try { await uploadFile(file, p=>setStatus(`${file.name} · ${p<100?`${p}% uploaded`:'processing'}`)); }
      catch(e) { setError((e as Error).message); }
    }
    setStatus(''); if (input.current) input.current.value=''; await load().catch(e=>setError(e.message));
  }
  async function remove(path: string, label: string) {
    if (!confirm(`Delete ${label}? This cannot be undone.`)) return;
    try { await api(path,{method:'DELETE'}); await load(); } catch(e) {setError((e as Error).message);}
  }
  return <AccountShell active="dashboard"><div className="eyebrow"><span className="live-dot"/> WORKSPACE OVERVIEW</div>
    <div className="page-heading"><div><h1>Welcome back, {user?.name.split(' ')[0]}.</h1><p>Your document intelligence workspace.</p></div>
      <div className="action-row"><button className="secondary-button" disabled={!!status} onClick={()=>input.current?.click()}><CloudUpload size={17}/> Upload documents</button><Link className="primary-button" href="/chat"><Plus size={18}/> New chat</Link></div></div>
    <input hidden ref={input} type="file" multiple accept=".pdf,.docx,.pptx,.png,.jpg,.jpeg,.webp" onChange={e=>e.target.files&&void upload(e.target.files)}/>
    {error && <div role="alert" className="notice error">{error}</div>}{status && <div className="notice">{status}</div>}
    <div className="stats-grid"><div className="stat-card"><FileText size={21}/><span className="eyebrow">Total documents</span><strong>{stats?.total_documents ?? '—'}</strong></div>
      <div className="stat-card"><MessageSquare size={21}/><span className="eyebrow">Total conversations</span><strong>{stats?.total_conversations ?? '—'}</strong></div></div>
    <div className="dashboard-columns"><section className="data-panel"><h2>Recent sessions</h2><div className="eyebrow">Conversation history</div>
      {stats?.sessions.length ? stats.sessions.map(s=><div className="data-row" key={s.id}><MessageSquare size={19}/><div><strong>{s.title}</strong><small>{new Date(s.created_at).toLocaleDateString()} · {s.message_count} messages</small></div><Link className="icon-button" href={`/chat/${s.id}`} aria-label={`Open ${s.title}`}><ArrowRight size={18}/></Link><button className="icon-button" aria-label={`Delete ${s.title}`} onClick={()=>void remove(`/api/chat/sessions/${s.id}`,'this conversation')}><Trash2 size={17}/></button></div>) : <p className="panel-empty">Your conversations will appear here.</p>}</section>
      <section className="data-panel"><h2>Your documents</h2><div className="eyebrow">Private source library</div>
      {stats?.documents.length ? stats.documents.map(d=><div className="data-row" key={d.id}><FileText size={19}/><div><strong>{d.name}</strong><small>{d.kind.toUpperCase()} · {d.status} · {d.pages} pages</small></div><button className="icon-button" aria-label={`Delete ${d.name}`} onClick={()=>void remove(`/api/documents/${d.id}`,'this document')}><Trash2 size={17}/></button></div>) : <p className="panel-empty">Upload a document to start your source library.</p>}</section></div>
  </AccountShell>;
}
