'use client';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, BookOpen, Eye, EyeOff, FileText, ShieldCheck, Sparkles } from 'lucide-react';
import { api, json } from '@/lib/api';
import { Brand } from './brand';

type Mode = 'login' | 'register' | 'forgot-password' | 'reset-password';
export function AuthForm({mode}: {mode: Mode}) {
  const router = useRouter();
  const [name, setName] = useState(''), [email, setEmail] = useState(''), [password, setPassword] = useState(''), [confirm, setConfirm] = useState('');
  const [visible, setVisible] = useState(false), [busy, setBusy] = useState(false), [error, setError] = useState(''), [success, setSuccess] = useState('');
  const register = mode === 'register', forgot = mode === 'forgot-password', reset = mode === 'reset-password';
  useEffect(() => {
    if (mode === 'login' || mode === 'register') api('/api/auth/me').then(() => router.replace('/dashboard')).catch(() => {});
  }, [mode, router]);
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError(''); setSuccess('');
    if ((register || reset) && password !== confirm) { setError('Passwords do not match.'); return; }
    setBusy(true);
    try {
      if (forgot) {
        const result = await api<{message: string}>('/api/auth/forgot-password', {method:'POST', body:json({email})});
        setSuccess(result.message);
      } else if (reset) {
        const token = new URLSearchParams(window.location.search).get('token') || '';
        await api('/api/auth/reset-password', {method:'POST', body:json({token, password})});
        setSuccess('Password updated. You can now sign in.');
      } else {
        await api(`/api/auth/${register ? 'register' : 'login'}`, {method:'POST', body:json(register ? {name, email, password} : {email, password})});
        router.replace('/dashboard');
      }
    } catch (err) { setError((err as Error).message); } finally { setBusy(false); }
  }
  const title = register ? 'Create your DOCUMIND AI account' : forgot ? 'Reset your password' : reset ? 'Choose a new password' : 'Welcome back to DOCUMIND AI';
  const subtitle = register ? 'Start exploring your documents with grounded AI intelligence.' : forgot ? 'Enter your account email to request a reset link.' : reset ? 'Enter and confirm your new password.' : 'Sign in to continue your document intelligence session.';
  const strength = Math.min(4, Number(password.length >= 10) + Number(password.length >= 14) + Number(/[A-Z]/.test(password) && /[a-z]/.test(password)) + Number(/[^a-zA-Z]/.test(password)));
  return <main className="auth-page">
    <section className="auth-story"><Brand/><div className="story-content"><div className="eyebrow"><span className="live-dot"/> DOCUMENT INTELLIGENCE</div>
      <h1>Ask your documents.<br/><em>Find the evidence.</em></h1>
      <p>Turn your files into a searchable workspace for grounded answers, with every source close at hand.</p>
      <div className="story-visual" aria-hidden="true"><div className="visual-sheet back"/><div className="visual-sheet front"><FileText size={25}/><i/><i/><i/><i/></div><div className="visual-chip"><ShieldCheck size={17}/> Evidence linked</div></div>
    </div><div className="story-foot"><BookOpen size={16}/> Grounded Document Intelligence</div></section>
    <section className="auth-form-side"><div className="auth-form-wrap"><div className="eyebrow"><Sparkles size={15}/> SECURE WORKSPACE</div><h2>{title}</h2><p className="muted">{subtitle}</p>
      <form onSubmit={submit} className="form-stack">
        {register && <label>Full name<input required minLength={2} maxLength={120} autoComplete="name" value={name} onChange={e=>setName(e.target.value)} placeholder="Your full name"/></label>}
        {!reset && <label>Email address<input type="email" required autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="you@example.com"/></label>}
        {!forgot && <label>Password<span className="password-field"><input required type={visible ? 'text' : 'password'} minLength={register || reset ? 10 : 1} maxLength={128} autoComplete={register || reset ? 'new-password' : 'current-password'} value={password} onChange={e=>setPassword(e.target.value)} placeholder={register || reset ? 'At least 10 characters' : 'Enter your password'}/><button type="button" className="icon-button" onClick={()=>setVisible(!visible)} aria-label={visible ? 'Hide password' : 'Show password'}>{visible ? <EyeOff size={18}/> : <Eye size={18}/>}</button></span></label>}
        {(register || reset) && <><div className="strength" aria-label={`Password strength ${strength} of 4`}>{[1,2,3,4].map(n=><i key={n} className={n <= strength ? 'filled' : ''}/>)}</div><label>Confirm password<input required type={visible ? 'text' : 'password'} minLength={10} maxLength={128} autoComplete="new-password" value={confirm} onChange={e=>setConfirm(e.target.value)} placeholder="Repeat your password"/></label></>}
        {mode === 'login' && <Link className="text-link align-right" href="/forgot-password">Forgot password?</Link>}
        {error && <div role="alert" className="notice error">{error}</div>}{success && <div role="status" className="notice success">{success}</div>}
        {!success && <button className="primary-button" disabled={busy}>{busy ? 'Please wait…' : register ? 'Register' : forgot ? 'Send reset link' : reset ? 'Update password' : 'Sign in'} <ArrowRight size={17}/></button>}
      </form>
      <div className="auth-switch">{register ? <>Already have an account? <Link href="/login">Sign in</Link></> : mode === 'login' ? <>Don’t have an account? <Link href="/register">Create one</Link></> : <Link href="/login">Back to sign in</Link>}</div>
    </div></section>
  </main>;
}
