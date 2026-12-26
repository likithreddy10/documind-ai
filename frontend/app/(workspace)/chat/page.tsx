'use client';
import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { api } from '@/lib/api';
import type { Session } from '@/lib/types';
export default function Page() {
  const router = useRouter(), started = useRef(false);
  const [error, setError] = useState('');
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    api<Session>('/api/chat/sessions', {method:'POST'}).then(s=>router.replace(`/chat/${s.id}`)).catch(e=>setError(e.message));
  }, [router]);
  return <div className="center-screen">{error ? <div className="notice error">{error} <button onClick={()=>location.reload()}>Retry</button></div> : <><span className="spinner"/> Creating conversation…</>}</div>;
}
