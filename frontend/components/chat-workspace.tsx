'use client';
import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowLeft, BookOpen, Check, ChevronRight, CloudUpload, FileText, FolderOpen, LayoutDashboard, LogOut, Paperclip, Send, Settings, ShieldCheck, Sparkles, X } from 'lucide-react';
import { api, json, uploadFile } from '@/lib/api';
import type { Citation, Doc, Message } from '@/lib/types';
import { Brand } from './brand';
import { useUser } from './auth-guard';

const accepted = '.pdf,.docx,.pptx,.png,.jpg,.jpeg,.webp';
const examples = ['Summarize this document.', 'What are the important points?', 'Explain the main topic.', 'What is the conclusion?'];
const pageLabel = (c: Citation) => c.kind === 'pptx' ? `slide ${c.page}` : c.kind === 'docx' ? `section ${c.page}` : `p.${c.page}`;
const timeLabel = (date: string) => new Date(date).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'});

export function ChatWorkspace({sessionId}: {sessionId: string}) {
  const user = useUser(), router = useRouter();
  const [docs, setDocs] = useState<Doc[]>([]), [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState(''), [busy, setBusy] = useState(false), [loading, setLoading] = useState(true);
  const [uploads, setUploads] = useState<{name:string; progress:number}[]>([]), [error, setError] = useState('');
  const [selected, setSelected] = useState<Citation | null>(null), [drawer, setDrawer] = useState<'sources'|'inspector'|null>(null);
  const [drag, setDrag] = useState(false), [engine, setEngine] = useState<'checking'|'ready'|'unconfigured'|'offline'>('checking');
  const input = useRef<HTMLInputElement>(null), bottom = useRef<HTMLDivElement>(null), sending = useRef(false), uploading = useRef(false);
  const processed = docs.filter(d=>d.status === 'processed').length;
  const loadDocs = useCallback(() => api<Doc[]>('/api/documents').then(setDocs), []);
  useEffect(() => {
    Promise.all([loadDocs(), api<Message[]>(`/api/chat/sessions/${sessionId}/messages`).then(setMessages)])
      .catch(e=>setError(e.message)).finally(()=>setLoading(false));
    api<{gemini_configured:boolean}>('/api/health').then(h=>setEngine(h.gemini_configured ? 'ready' : 'unconfigured')).catch(()=>setEngine('offline'));
  }, [sessionId, loadDocs]);
  useEffect(()=>{ bottom.current?.scrollIntoView({behavior:'smooth', block:'end'}); }, [messages, busy]);

  async function addFiles(files: FileList | File[]) {
    if (uploading.current) return;
    const list = Array.from(files);
    if (!list.length) return;
    uploading.current = true; setError('');
    for (const file of list) {
      if (!/\.(pdf|docx|pptx|png|jpe?g|webp)$/i.test(file.name) || file.size > 20*1024*1024) {
        setError(`${file.name}: choose a supported file up to 20 MB.`); continue;
      }
      setUploads([{name:file.name, progress:0}]);
      try {
        const doc = await uploadFile(file, progress=>setUploads([{name:file.name, progress}]));
        setDocs(prev=>[doc, ...prev]);
      } catch (e) { setError(`${file.name}: ${(e as Error).message}`); }
    }
    setUploads([]); uploading.current = false;
    if (input.current) input.current.value = '';
  }
  async function removeDoc(doc: Doc) {
    if (!window.confirm(`Remove ${doc.name}? Citations to this file will also be removed.`)) return;
    try { await api(`/api/documents/${doc.id}`, {method:'DELETE'}); setDocs(p=>p.filter(d=>d.id!==doc.id));
      setSelected(null); setMessages(await api<Message[]>(`/api/chat/sessions/${sessionId}/messages`));
    } catch(e) { setError((e as Error).message); }
  }
  async function ask(e?: React.FormEvent) {
    e?.preventDefault(); const question = draft.trim();
    if (!question || !processed || sending.current) return;
    sending.current = true; setBusy(true); setError(''); setDraft('');
    const pending: Message = {id:'pending', role:'user', text:question, created_at:new Date().toISOString(), citations:[]};
    setMessages(p=>[...p,pending]);
    try {
      const result = await api<Message[]>(`/api/chat/sessions/${sessionId}/ask`, {method:'POST', body:json({question})});
      setMessages(p=>[...p.filter(m=>m.id!=='pending'), ...result]);
    } catch(e) { setMessages(p=>p.filter(m=>m.id!=='pending')); setDraft(question); setError((e as Error).message); }
    finally { sending.current = false; setBusy(false); }
  }
  async function inspect(c: Citation) {
    try { const evidence = await api<Citation>(`/api/citations/${c.id}`); setSelected(evidence); setDrawer('inspector'); }
    catch(e) { setError((e as Error).message); }
  }
  async function logout() {
    try { await api('/api/auth/logout', {method:'POST'}); router.replace('/login'); } catch(e) { setError((e as Error).message); }
  }
  const chooseFile = () => input.current?.click();
  return <div className="workspace">
    {drawer && <button aria-label="Close panel" className="drawer-scrim" onClick={()=>setDrawer(null)}/>}
    <aside className={`source-sidebar ${drawer==='sources' ? 'drawer-open' : ''}`}>
      <div className="sidebar-brand"><Link href="/dashboard" aria-label="Open dashboard"><Brand/></Link><span className="live-dot"/><button className="drawer-close icon-button" onClick={()=>setDrawer(null)} aria-label="Close sources"><X size={19}/></button></div>
      <div className="sidebar-scroll">
        <div className="engine-card"><span className="engine-icon"><Sparkles size={19}/></span><div><div className="eyebrow">Inference engine</div><strong>Gemini 2.5 Flash</strong>{engine==='unconfigured' && <small className="engine-note">API key required</small>}{engine==='offline' && <small className="engine-note">Backend unavailable</small>}</div><span title={engine==='ready'?'Configured':engine==='unconfigured'?'API key required':engine} className={`engine-status ${engine==='ready'?'ready':''}`}>{engine==='ready'?<Check size={14}/>:<span/>}</span></div>
        <input ref={input} type="file" multiple accept={accepted} hidden onChange={e=>e.target.files && void addFiles(e.target.files)}/>
        <button className={`dropzone ${drag?'dragging':''}`} onClick={chooseFile} onDragOver={e=>{e.preventDefault();setDrag(true);}} onDragLeave={()=>setDrag(false)} onDrop={e=>{e.preventDefault();setDrag(false);void addFiles(e.dataTransfer.files);}} disabled={!!uploads.length}>
          <span className="upload-icon"><CloudUpload size={23}/></span><strong>Add source documents</strong><span>Drop files or browse · max 20 MB</span><small>PDF · PPTX · DOCX · IMG</small>
        </button>
        {uploads.map(u=><div className="upload-progress" key={u.name}><strong>{u.name}</strong><span>{u.progress<100?`Uploading ${u.progress}%`:'Extracting and indexing…'}</span><i style={{width:`${Math.max(u.progress,5)}%`}}/></div>)}
        <div className="section-label"><span>Session sources</span><b>{String(docs.length).padStart(2,'0')}</b></div>
        {docs.length===0 ? <div className="shelf-empty"><Paperclip size={17}/> <span>Your temporary source shelf is empty.</span></div> : <div className="source-list">{docs.map(d=><div className="source-item" key={d.id}>
          <span className="source-file"><FileText size={17}/></span><div><strong title={d.name}>{d.name}</strong><small><span className="tiny-dot"/> {d.status} · {d.pages} {d.kind==='pptx'?'slides':d.kind==='docx'?'sections':'pages'}</small></div>
          <button className="icon-button" aria-label={`Remove ${d.name}`} onClick={()=>void removeDoc(d)}><X size={15}/></button></div>)}</div>}
      </div>
      <div className="sidebar-footer"><div className="retention"><ShieldCheck size={16}/> Private workspace · files are saved</div>
        <div className="profile"><span className="avatar">{user?.name.split(' ').map(s=>s[0]).slice(0,2).join('').toUpperCase()}</span><div><strong>{user?.name}</strong><small>{user?.email}</small></div>
          <Link className="icon-button" href="/settings" aria-label="Account settings"><Settings size={17}/></Link><button className="icon-button" onClick={()=>void logout()} aria-label="Log out"><LogOut size={17}/></button></div>
        <Link className="dashboard-link" href="/dashboard"><LayoutDashboard size={15}/> Dashboard <ChevronRight size={14}/></Link>
      </div>
    </aside>
    <main className="chat-panel">
      <header className="workspace-header"><div><div className="eyebrow">Document Q&amp;A / Live session</div><h1>Ask your documents.</h1></div>
        <div className="header-status"><button className="panel-toggle icon-button" onClick={()=>setDrawer('sources')} aria-label="Open sources"><FolderOpen size={20}/></button>
          <span className="ground-badge"><span className="live-dot"/> Strict grounding</span><span className="source-count">{processed} {processed===1?'source':'sources'}</span>
          <button className="inspector-toggle icon-button" onClick={()=>setDrawer('inspector')} aria-label="Open evidence window"><BookOpen size={20}/></button></div>
      </header>
      <div className="conversation">
        {loading ? <div className="inline-loading"><span className="spinner"/> Loading conversation…</div> : messages.length===0 ? <div className="welcome">
          <div className="welcome-icon"><BookOpen size={30} strokeWidth={1.4}/><span><Sparkles size={13}/></span></div>
          <div className="eyebrow">Grounded document intelligence</div><h2>Your evidence workspace</h2>
          <p>{processed ? 'Your sources are ready. Ask a question to explore the evidence in your documents.' : 'Upload a document and ask questions. DOCUMIND AI will answer using evidence from your sources.'}</p>
          {!processed && <button className="primary-button welcome-upload" onClick={chooseFile}><CloudUpload size={17}/> Upload documents</button>}
          <div className="suggestion-label">Try asking</div><div className="suggestions">{examples.map(q=><button key={q} onClick={()=>{setDraft(q); if (!processed) chooseFile();}}>{q}<ChevronRight size={15}/></button>)}</div>
        </div> : <div className="messages">{messages.map(m=><div key={m.id} className={`message-row ${m.role}`}>
          {m.role==='assistant' && <span className="message-avatar"><Sparkles size={16}/></span>}
          <div className="message-card"><div className="message-meta"><span>{m.role==='user'?'Your question':'DOCUMIND AI · Grounded answer'}</span><time>{timeLabel(m.created_at)}</time></div>
            <div className="message-text">{m.role==='assistant'?m.text.replace(/\s*\[S\d+\]/g,''):m.text}</div>{m.citations.length>0 && <div className="citations">{m.citations.map(c=><button className={`citation ${selected?.id===c.id?'selected':''}`} key={c.id} onClick={()=>void inspect(c)}><BookOpen size={14}/> {c.document_name} · {pageLabel(c)}</button>)}</div>}</div>
          {m.role==='user' && <span className="message-avatar you">YOU</span>}
        </div>)}</div>}
        {busy && <div className="inline-loading"><span className="spinner"/> DOCUMIND AI is analyzing your documents…</div>}<div ref={bottom}/>
      </div>
      <div className="composer-wrap">{error && <div role="alert" className="notice error">{error}<button className="icon-button" onClick={()=>setError('')} aria-label="Dismiss error"><X size={16}/></button></div>}
        <form className="composer" onSubmit={ask}><textarea value={draft} onChange={e=>setDraft(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();void ask();}}} placeholder={processed?'Ask a question about your documents…':'Upload a document to begin…'} rows={2} maxLength={3000} aria-label="Your question"/>
          <div className="composer-bottom"><button type="button" className="icon-button" onClick={chooseFile} aria-label="Attach documents"><Paperclip size={18}/></button><span>Grounded answers only · Shift + Enter for new line</span><button className="send-button" disabled={!draft.trim()||!processed||busy}><Send size={16}/> {busy?'Working':'Ask'}</button></div>
        </form>
      </div>
    </main>
    <aside className={`inspector ${drawer==='inspector'?'drawer-open':''}`}>
      <header className="inspector-header"><div><div className="eyebrow">Source inspector</div><h2>Evidence window</h2></div><span className="shield-icon"><ShieldCheck size={19}/></span><button className="drawer-close icon-button" onClick={()=>setDrawer(null)} aria-label="Close evidence"><X size={18}/></button></header>
      <div className="inspector-body">{selected ? <div className="evidence-detail">
        <button className="back-evidence" onClick={()=>setSelected(null)}><ArrowLeft size={14}/> Clear selection</button>
        <div><div className="eyebrow">Document</div><strong>{selected.document_name}</strong></div>
        <div className="evidence-grid"><div><div className="eyebrow">{selected.kind==='pptx'?'Slide':selected.kind==='docx'?'Section':'Page'}</div><strong>{selected.page}</strong></div><div><div className="eyebrow">Relevance score</div><strong>{selected.similarity_score.toFixed(3)}</strong></div></div>
        <div><div className="eyebrow">Supporting passage</div><blockquote>{selected.supporting_text}</blockquote></div>
        {selected.question && <div><div className="eyebrow">Original question</div><p>{selected.question}</p></div>}
        {selected.answer && <div><div className="eyebrow">Grounded answer</div><p>{selected.answer.replace(/\s*\[S\d+\]/g,'')}</p></div>}
      </div> : <div className="inspector-empty"><span className="empty-book"><BookOpen size={21}/></span><div className="eyebrow">No citation selected</div><p>Click a page reference in an answer to inspect the exact supporting passage.</p></div>}</div>
      <div className="contract"><div className="eyebrow">Grounding contract</div><p>Every answer is constrained to locally extracted content. If claims cannot be supported, DOCUMIND AI will say so.</p></div>
    </aside>
  </div>;
}
