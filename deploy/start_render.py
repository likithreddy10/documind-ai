"""Run the API on loopback and the public Next.js server on Render's PORT."""
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

env = os.environ.copy()
public_url = env.get('RENDER_EXTERNAL_URL', '').rstrip('/')
if public_url:
    env.setdefault('FRONTEND_URL', public_url)
    env.setdefault('BACKEND_URL', public_url)

children = []
stopping = False


def stop(*_):
    global stopping
    stopping = True
    for child in children:
        if child.poll() is None:
            child.terminate()


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)
try:
    children.append(subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app',
        '--host', '127.0.0.1', '--port', '8000'], cwd='/app/backend', env=env))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(180):
        if stopping or children[0].poll() is not None:
            raise RuntimeError('API stopped during startup')
        try:
            with opener.open('http://127.0.0.1:8000/api/health', timeout=1):
                break
        except (OSError, urllib.error.URLError):
            time.sleep(0.5)
    else:
        raise RuntimeError('API startup timed out')
    children.append(subprocess.Popen(['node', 'node_modules/next/dist/bin/next', 'start',
        '--hostname', '0.0.0.0', '--port', env.get('PORT', '10000')], cwd='/app/frontend', env=env))
    while not stopping and all(child.poll() is None for child in children):
        time.sleep(0.5)
    if not stopping:
        raise RuntimeError('A service process exited unexpectedly')
finally:
    stop()
    for child in children:
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
