"""Start Cue's backend, worker, and frontend as one supervised application."""

from pathlib import Path
import os
import shutil
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener


ROOT = Path(__file__).resolve().parent
BACKEND_URL = 'http://127.0.0.1:8000/api/auth/me/'
FRONTEND_URL = 'http://127.0.0.1:5173/'
# These probes only contact our local services, never a system or VPN proxy.
LOCAL_HTTP = build_opener(ProxyHandler({}))


def cue_backend_ready(timeout=1.0):
    try:
        request = Request(BACKEND_URL, headers={'Accept': 'application/json'})
        with LOCAL_HTTP.open(request, timeout=timeout) as response:
            content_type = response.headers.get('Content-Type', '')
            return response.status < 500 and 'application/json' in content_type
    except HTTPError as error:
        return error.code < 500 and 'application/json' in (error.headers.get('Content-Type', ''))
    except (OSError, URLError):
        return False


def cue_frontend_ready(timeout=5.0):
    try:
        request = Request(FRONTEND_URL, headers={'Accept': 'text/html'})
        with LOCAL_HTTP.open(request, timeout=timeout) as response:
            return response.status < 500 and 'text/html' in response.headers.get('Content-Type', '')
    except (HTTPError, OSError, URLError):
        return False


def cue_frontend_listening(timeout=1.0):
    """Vite's listener is enough once we know this launcher owns its process."""
    for host in ('127.0.0.1', '::1'):
        try:
            with socket.create_connection((host, 5173), timeout=timeout):
                return True
        except OSError:
            pass
    return False


def stop_owned_process(process):
    if process is None or process.poll() is not None:
        return
    if os.name == 'nt':
        subprocess.run(
            ['taskkill', '/PID', str(process.pid), '/T', '/F'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        process.terminate()


def main():
    python = Path(sys.executable)
    npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm')
    if not npm:
        raise SystemExit('Cue could not find npm. Install Node.js and reopen this launcher.')
    vite = ROOT / 'frontend' / 'node_modules' / '.bin' / ('vite.cmd' if os.name == 'nt' else 'vite')
    if not vite.is_file():
        raise SystemExit(
            'Cue frontend dependencies are not installed. From this folder, run '
            'npm --prefix frontend ci --prefer-offline --no-audit --no-fund --fetch-retries=1 --fetch-timeout=180000, then run run_app.bat again.'
        )

    print('[Cue] Applying database updates…', flush=True)
    subprocess.run([str(python), '-B', 'manage.py', 'migrate', '--noinput'], cwd=ROOT, check=True)
    print('[Cue] Checking saved WhatsApp sessions…', flush=True)
    subprocess.run([str(python), '-B', 'manage.py', 'cue_restore_whatsapp'], cwd=ROOT, check=False)

    env = dict(os.environ, PYTHONUNBUFFERED='1')
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
    backend = worker = frontend = None
    owns_backend = not cue_backend_ready()
    owns_frontend = not cue_frontend_ready()
    try:
        if owns_backend:
            print('[Cue] Starting Django on http://127.0.0.1:8000…', flush=True)
            backend = subprocess.Popen(
                [str(python), '-B', 'manage.py', 'runserver', '127.0.0.1:8000', '--noreload'],
                cwd=ROOT,
                env=env,
                creationflags=flags,
            )
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline and not cue_backend_ready():
                if backend.poll() is not None:
                    raise RuntimeError(f'Django stopped during startup (exit code {backend.returncode}).')
                time.sleep(0.4)
            if not cue_backend_ready():
                raise RuntimeError('Django did not become ready on port 8000 within 25 seconds.')
        else:
            print('[Cue] Reusing the Cue backend already running on port 8000.', flush=True)

        print('[Cue] Backend ready. Starting message worker…', flush=True)
        worker = subprocess.Popen(
            [str(python), '-B', 'manage.py', 'cue_worker'] + (['--desktop-alerts'] if os.name == 'nt' else []),
            cwd=ROOT,
            env=env,
            creationflags=flags,
        )
        if owns_frontend:
            print('[Cue] Starting frontend on http://localhost:5173…', flush=True)
            frontend = subprocess.Popen(
                [npm, 'run', 'dev'],
                cwd=ROOT / 'frontend',
                env=env,
                creationflags=flags,
            )
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline and not cue_frontend_listening():
                if frontend.poll() is not None:
                    raise RuntimeError(f'Vite stopped during startup (exit code {frontend.returncode}).')
                time.sleep(0.4)
            if not cue_frontend_listening():
                raise RuntimeError('Vite did not open port 5173 within 25 seconds.')
        else:
            print('[Cue] Reusing the Cue frontend already running on port 5173.', flush=True)
        print('[Cue] Open http://localhost:5173 — press Ctrl+C here to stop Cue.', flush=True)

        while True:
            if backend is not None and backend.poll() is not None:
                raise RuntimeError(f'Django stopped unexpectedly (exit code {backend.returncode}).')
            if worker is not None and worker.poll() is not None:
                if worker.returncode == 0:
                    print('[Cue] Another message worker already owns the worker lock.', flush=True)
                    worker = None
                else:
                    raise RuntimeError(f'The email and push worker stopped unexpectedly (exit code {worker.returncode}).')
            if frontend is not None and frontend.poll() is not None:
                raise RuntimeError(f'Vite stopped unexpectedly (exit code {frontend.returncode}).')
            if not cue_backend_ready():
                raise RuntimeError('The Cue backend is no longer responding on port 8000.')
            if owns_frontend and not cue_frontend_listening():
                raise RuntimeError('The Cue frontend is no longer listening on port 5173.')
            if not owns_frontend and not cue_frontend_ready():
                raise RuntimeError('The reused Cue frontend is no longer responding on port 5173.')
            time.sleep(1.5)
    except KeyboardInterrupt:
        print('\n[Cue] Stopping services…', flush=True)
    finally:
        for process in (frontend, worker, backend):
            stop_owned_process(process)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f'[Cue] Startup failed: {error}', file=sys.stderr, flush=True)
        raise SystemExit(1)
