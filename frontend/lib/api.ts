// Production can use the Next.js /api proxy to keep session cookies first-party.
const configuredApi = process.env.NEXT_PUBLIC_API_URL ||
  (process.env.NODE_ENV === 'production' ? 'same-origin' : 'http://localhost:8000');
export const API = configuredApi === 'same-origin' ? '' : configuredApi.replace(/\/$/, '');

function errorMessage(detail: unknown): string {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((x: {msg?: string}) => x.msg || 'Invalid input').join('. ');
  return 'Something went wrong. Please try again.';
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API}${path}`, { ...options, credentials: 'include', cache: 'no-store',
      headers: { ...(options.body && !(options.body instanceof FormData) ? {'Content-Type': 'application/json'} : {}), ...options.headers } });
  } catch { throw new Error('Cannot reach the backend. Check that the API is running.'); }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(errorMessage(data.detail));
  return data as T;
}

export function uploadFile(file: File, progress: (percent: number) => void): Promise<import('./types').Doc> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${API}/api/documents`);
    xhr.withCredentials = true;
    xhr.upload.onprogress = e => { if (e.lengthComputable) progress(Math.round(e.loaded / e.total * 100)); };
    xhr.onerror = () => reject(new Error('Cannot reach the backend.'));
    xhr.onload = () => {
      let data;
      try { data = JSON.parse(xhr.responseText); } catch { reject(new Error('Invalid server response.')); return; }
      if (xhr.status >= 200 && xhr.status < 300) resolve(data);
      else reject(new Error(errorMessage(data.detail)));
    };
    const form = new FormData(); form.append('file', file); xhr.send(form);
  });
}

export const json = (value: unknown) => JSON.stringify(value);
