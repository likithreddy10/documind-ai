"""Start both built services and exercise HTTP locally with a temporary database.

Run from backend after `npm run build` in frontend. No Gemini key is required.
"""
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import httpx
import pymupdf

ROOT = Path(__file__).resolve().parents[2]


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def wait_for(client, url, process):
    for _ in range(120):
        if process.poll() is not None:
            raise RuntimeError(f'Service exited with code {process.returncode}: {url}')
        try:
            if client.get(url).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(.5)
    raise RuntimeError(f'Service did not start: {url}')


def main():
    backend_port, frontend_port = free_port(), free_port()
    node = shutil.which('node')
    if not node:
        raise RuntimeError('Node.js is required.')
    with tempfile.TemporaryDirectory(prefix='documind-smoke-', ignore_cleanup_errors=True) as temp:
        folder = Path(temp)
        env = os.environ.copy()
        env.update(DATABASE_URL=f"sqlite:///{(folder / 'smoke.db').as_posix()}",
                   UPLOAD_DIR=str(folder / 'uploads'), GEMINI_API_KEY='',
                   SECRET_KEY='temporary-smoke-test-signing-key-0123456789',
                   EMBEDDING_CACHE_DIR=str(ROOT / 'backend/data/model-cache'))
        processes = []
        with (folder / 'services.log').open('w+', encoding='utf-8') as log:
            try:
                processes.append(subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app',
                    '--host', '127.0.0.1', '--port', str(backend_port)], cwd=ROOT / 'backend', env=env, stdout=log, stderr=log))
                processes.append(subprocess.Popen([node, 'node_modules/next/dist/bin/next', 'start',
                    '--hostname', '127.0.0.1', '--port', str(frontend_port)], cwd=ROOT / 'frontend', env=env, stdout=log, stderr=log))
                with httpx.Client(trust_env=False, timeout=120) as client:
                    api = f'http://127.0.0.1:{backend_port}'
                    web = f'http://127.0.0.1:{frontend_port}'
                    wait_for(client, api + '/api/health', processes[0])
                    wait_for(client, web + '/login', processes[1])
                    assert 'Welcome back to DOCUMIND AI' in client.get(web + '/login').text
                    assert 'Create your DOCUMIND AI account' in client.get(web + '/register').text
                    r = client.post(api + '/api/auth/register', json={'name':'Smoke User',
                        'email':'smoke@example.com', 'password':'Smoke-test-password-123!'})
                    r.raise_for_status()
                    pdf = pymupdf.open()
                    pdf.new_page().insert_text((72,72), 'Your journey is scheduled for 26-Nov-2026. The train departs Bengaluru at 08:30 AM.')
                    data = pdf.tobytes(); pdf.close()
                    r = client.post(api + '/api/documents', files={'file':('ticket.pdf', data, 'application/pdf')})
                    r.raise_for_status()
                    assert r.json()['status'] == 'processed'
                    session = client.post(api + '/api/chat/sessions'); session.raise_for_status()
                    r = client.post(api + f"/api/chat/sessions/{session.json()['id']}/ask", json={'question':'When is the journey?'})
                    assert r.status_code == 503 and 'Gemini' in r.json()['detail']
                    print('Frontend and API started. Registration, real PDF extraction, FastEmbed upload and missing-key handling passed.')
            except Exception:
                log.flush(); log.seek(0); print(log.read()[-6000:]); raise
            finally:
                for process in processes:
                    process.terminate()
                for process in processes:
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill(); process.wait()


if __name__ == '__main__':
    main()
