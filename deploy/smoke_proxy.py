"""Verify the Render same-origin proxy after building with API_PROXY_URL set.

Run from the project root with the backend virtual environment's Python.
Port 8000 must be free. Uses a temporary database and no Gemini key.
"""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import httpx
import pymupdf

ROOT = Path(__file__).resolve().parents[1]


def main():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    with tempfile.TemporaryDirectory(prefix='documind-proxy-', ignore_cleanup_errors=True) as tmp:
        folder = Path(tmp)
        env = os.environ.copy()
        env.update(ENVIRONMENT='development', COOKIE_SECURE='false', SECRET_KEY='temporary-proxy-smoke-secret-0123456789',
            GEMINI_API_KEY='', FRONTEND_URL=url, BACKEND_URL=url, API_PROXY_URL='http://127.0.0.1:8000',
            NEXT_PUBLIC_API_URL='same-origin', DATABASE_URL=f"sqlite:///{(folder / 'test.db').as_posix()}",
            UPLOAD_DIR=str(folder / 'uploads'), EMBEDDING_CACHE_DIR=str(ROOT / 'backend/data/model-cache'))
        processes = []
        with (folder / 'services.log').open('w+', encoding='utf-8') as log:
            try:
                processes.append(subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1',
                    '--port', '8000'], cwd=ROOT / 'backend', env=env, stdout=log, stderr=log))
                processes.append(subprocess.Popen(['node', 'node_modules/next/dist/bin/next', 'start', '--hostname', '127.0.0.1',
                    '--port', str(port)], cwd=ROOT / 'frontend', env=env, stdout=log, stderr=log))
                with httpx.Client(base_url=url, headers={'Origin': url}, trust_env=False, timeout=180) as client:
                    for _ in range(180):
                        if any(p.poll() is not None for p in processes):
                            raise RuntimeError('A service exited during startup')
                        try:
                            if client.get('/api/health').status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        time.sleep(.5)
                    else:
                        raise RuntimeError('Proxy did not become ready')
                    response = client.post('/api/auth/register', json={'name': 'Proxy Test',
                        'email': 'proxy@example.com', 'password': 'Proxy-test-password-123!'})
                    response.raise_for_status()
                    assert 'httponly' in response.headers['set-cookie'].lower()
                    assert client.get('/api/auth/me').status_code == 200
                    pdf = pymupdf.open()
                    pdf.new_page().insert_text((72, 72), 'The train departs Bengaluru at 08:30 AM on 26-Nov-2026.')
                    pdf.embfile_add('padding.bin', os.urandom(11 * 1024 * 1024))
                    data = pdf.tobytes(); pdf.close()
                    assert len(data) > 10 * 1024 * 1024
                    upload = client.post('/api/documents', files={'file': ('ticket.pdf', data, 'application/pdf')})
                    upload.raise_for_status()
                    assert upload.json()['status'] == 'processed'
                    print('Same-origin cookie login and an 11 MB PDF upload passed through the Next.js proxy.')
            except Exception:
                log.flush(); log.seek(0); print(log.read()[-6000:].encode('ascii', 'replace').decode('ascii')); raise
            finally:
                for p in processes:
                    p.terminate()
                for p in processes:
                    try:
                        p.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        p.kill(); p.wait()


if __name__ == '__main__':
    main()
