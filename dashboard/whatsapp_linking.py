"""Per-user WhatsApp linking without shared artifacts or global process kills."""
import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid
from django.conf import settings
from dashboard.worker_lock import worker_lock
from dashboard.whatsapp_runtime import browser_unavailable_reason

BASE_DIR = Path(__file__).resolve().parent.parent
START_TIMEOUT, LINK_TIMEOUT, ARTIFACT_TTL = 120, 180, 75


class LinkingError(Exception):
    def __init__(self, message, status=503):
        super().__init__(message)
        self.status = status


def session_path(user_id):
    if isinstance(user_id, bool) or not str(user_id).isdigit() or int(user_id) < 1:
        raise ValueError('A valid user ID is required.')
    # Resolve this per call so tests can isolate BASE_DIR and production can
    # mount durable state through CUE_DATA_DIR.
    root = Path(os.getenv('CUE_DATA_DIR') or BASE_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    path = root / f'whatsapp_session_{int(user_id)}'
    if path.is_symlink() or path.resolve().parent != root:
        raise LinkingError('Invalid WhatsApp session directory.')
    return path


def read_json(path):
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def write_json(path, data):
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    temporary.write_text(json.dumps(data), encoding='utf-8')
    for attempt in range(5):
        try:
            os.replace(temporary, path)
            return
        except OSError:
            if attempt == 4:
                raise
            time.sleep(0.02 * (attempt + 1))


def _process_started_at(pid):
    """Return an OS process creation token, or None when it cannot be read."""
    if not pid or pid < 1:
        return None
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        # PROCESS_QUERY_LIMITED_INFORMATION is required by GetProcessTimes.
        handle = kernel.OpenProcess(0x00001000, False, pid)
        if not handle:
            return None
        try:
            created, exited, kernel_time, user_time = (wintypes.FILETIME() for _ in range(4))
            if not kernel.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited),
                                          ctypes.byref(kernel_time), ctypes.byref(user_time)):
                return None
            return (created.dwHighDateTime << 32) | created.dwLowDateTime
        finally:
            kernel.CloseHandle(handle)
    try:
        # Linux start time is stable for the life of a PID and avoids wall-clock races.
        return int(Path(f'/proc/{pid}/stat').read_text().split()[21])
    except (OSError, ValueError, IndexError):
        return None


def process_running(pid, started_at=None):
    if not pid or pid < 1:
        return False
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x00100000, False, pid)
        if not handle:
            if ctypes.get_last_error() != 5:
                return False
            return started_at is None or _process_started_at(pid) == started_at
        try:
            running = kernel.WaitForSingleObject(handle, 0) == 258
        finally:
            kernel.CloseHandle(handle)
        return running and (started_at is None or _process_started_at(pid) == started_at)
    try:
        # A killed child can remain a zombie until its parent reaps it. kill(0)
        # alone reports that PID as alive and would permanently occupy a slot.
        try:
            if Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[0] == 'Z':
                return False
        except (OSError, IndexError):
            pass
        os.kill(pid, 0)
        return started_at is None or _process_started_at(pid) == started_at
    except ProcessLookupError:
        return False
    except PermissionError:
        return started_at is None or _process_started_at(pid) == started_at


def _process_record(path):
    try:
        raw = (path / 'daemon.pid').read_text().strip()
        if raw.startswith('{'):
            record = json.loads(raw)
            return int(record['pid']), int(record['started_at'])
        pid = int(raw)
        try:
            started_at = int((path / 'daemon.started').read_text().strip())
        except (OSError, ValueError):
            started_at = None
        return pid, started_at
    except (OSError, ValueError, KeyError, TypeError):
        return None, None


def write_process_record(path, pid=None):
    pid = os.getpid() if pid is None else int(pid)
    started_at = _process_started_at(pid)
    path.write_text(str(pid))
    started_path = path.with_name('daemon.started')
    if started_at is None:
        started_path.unlink(missing_ok=True)
    else:
        started_path.write_text(str(started_at))


def _daemon_running(path):
    return process_running(*_process_record(path))


def has_saved_whatsapp_session(user_id=None):
    if settings.CUE_WHATSAPP_TRANSPORT == 'socket':
        from dashboard.models import WhatsAppSocketSession
        return WhatsAppSocketSession.objects.filter(user_id=user_id).exists()
    if (session_path(user_id) / 'user_data' / 'Default').is_dir():
        return True
    from dashboard.models import WhatsAppSessionBackup
    return WhatsAppSessionBackup.objects.filter(user_id=user_id).exists()


def get_whatsapp_status(user_id):
    """Read only. Artifacts must belong to the current request and still be fresh."""
    unavailable = browser_unavailable_reason()
    if unavailable:
        return dict(
            connected=False, alive=False, has_saved=False, has_qr=False,
            qr_image=None, pairing_code=None, daemon_running=False,
            daemon_status='unavailable',
            status_detail=unavailable,
            heartbeat_age=None, request_id=None, linking_mode=None,
        )
    path, now = session_path(user_id), time.time()
    state, operation = read_json(path / 'status.json'), read_json(path / 'operation.json')
    try:
        age = now - float((path / 'heartbeat.txt').read_text())
    except (OSError, ValueError):
        age = None
    running = _daemon_running(path)
    alive = running and age is not None and 0 <= age < 35
    operation_age = now - operation.get('timestamp', 0)
    mode = operation.get('mode')
    status, detail = state.get('status', 'disconnected'), state.get('detail', '')
    connected = bool(alive and status == 'connected' and (path / 'connected.flag').exists() and not (path / 'stop.flag').exists())
    qr_image = pairing_code = None
    def fresh(name):
        try:
            modified = (path / name).stat().st_mtime
            return modified >= operation.get('timestamp', now) and 0 <= now - modified < ARTIFACT_TTL
        except OSError:
            return False
    if not connected:
        if not running:
            if status == 'error' and detail:
                # Preserve the worker's actual browser failure so the UI and
                # Render logs point to the real cause instead of a generic retry.
                pass
            elif mode in ('qr', 'pair', 'restart') and 0 <= operation_age < START_TIMEOUT and status not in ('error', 'disconnected'):
                status, detail = 'initializing', 'Starting WhatsApp…'
            elif mode in ('qr', 'pair', 'restart'):
                status, detail = 'error', 'WhatsApp could not start or has stopped. Try again.'
            else:
                status, detail = 'disconnected', 'WhatsApp is disconnected.'
        elif not alive:
            if 0 <= operation_age < START_TIMEOUT:
                status = 'initializing'
                detail = 'Restoring saved WhatsApp session…' if mode == 'restart' else 'Starting WhatsApp…'
            else:
                status, detail = 'error', 'WhatsApp is not responding. Try restarting it.'
        elif (path / 'stop.flag').exists():
            status, detail = 'stopping', 'Waiting for WhatsApp to close…'
        elif status in ('connecting', 'syncing_chats', 'restoring_session', 'reconnecting'):
            # A code can remain on disk after the phone accepts it. Do not let
            # that artifact replace the worker's connection progress.
            if now - state.get('timestamp', operation.get('timestamp', 0)) >= LINK_TIMEOUT:
                status, detail = 'error', 'WhatsApp did not finish connecting. Please retry linking.'
        elif mode == 'pair':
            if fresh('pair_code.txt') and status not in ('pairing_failed', 'error'):
                try:
                    code = (path / 'pair_code.txt').read_text().strip()
                    if re.fullmatch(r'[A-Z0-9]{4}-?[A-Z0-9]{4}', code):
                        pairing_code = code
                        status, detail = 'pair_code_ready', 'Enter this code in WhatsApp on your phone.'
                except OSError:
                    pass
            if not pairing_code and status not in ('pairing_failed', 'error'):
                if operation_age >= LINK_TIMEOUT:
                    status, detail = 'pairing_failed', 'No valid pairing code is available. Submit your number again or use QR linking.'
                else:
                    status, detail = 'pairing_requested', 'Requesting a code for your submitted phone number…'
        elif mode in ('qr', 'restart'):
            if fresh('qr_code.png') and status == 'qr_ready':
                try:
                    qr_image = 'data:image/png;base64,' + base64.b64encode((path / 'qr_code.png').read_bytes()).decode()
                except OSError:
                    pass
            elif operation_age >= LINK_TIMEOUT and status not in ('error', 'pairing_failed') \
                    and not (status == 'reconnecting' and now - state.get('timestamp', 0) < START_TIMEOUT):
                status, detail = 'error', 'No QR code is available. Click Generate QR Code to retry.'
    return dict(connected=connected, alive=alive, has_saved=has_saved_whatsapp_session(user_id),
        has_qr=qr_image is not None, qr_image=qr_image, pairing_code=pairing_code,
        daemon_running=running, daemon_status='connected' if connected else status,
        status_detail=detail, heartbeat_age=round(age, 1) if age is not None else None,
        request_id=operation.get('request_id'), linking_mode=mode)


def _stop(path, timeout=6):
    (path / 'stop.flag').write_text(str(time.time()))
    deadline = time.monotonic() + timeout
    while _daemon_running(path):
        if time.monotonic() >= deadline:
            raise LinkingError('WhatsApp is still closing. Wait a moment, then retry.', 409)
        time.sleep(0.1)
    with worker_lock(path / 'daemon.lock') as acquired:
        if not acquired:
            raise LinkingError('WhatsApp is still closing. Wait a moment, then retry.', 409)


def _request_remote_logout(path, timeout=15):
    """Ask the live browser worker to revoke its linked-device session."""
    if not _daemon_running(path):
        return False
    complete = path / 'logout_complete.flag'
    failed = path / 'logout_failed.flag'
    complete.unlink(missing_ok=True)
    failed.unlink(missing_ok=True)
    (path / 'logout.flag').write_text(str(time.time()))
    deadline = time.monotonic() + timeout
    while _daemon_running(path) and time.monotonic() < deadline:
        if complete.exists():
            return True
        if failed.exists():
            return False
        time.sleep(0.1)
    return complete.exists()


def link_session(user_id, action, phone=None, pairing=None):
    if action not in ('qr', 'pair', 'restart', 'disconnect'):
        raise ValueError('Unknown WhatsApp action.')
    unavailable = browser_unavailable_reason()
    if unavailable and action != 'disconnect':
        raise LinkingError(unavailable, 503)
    if action == 'pair':
        if not isinstance(phone, str):
            raise LinkingError('Enter your phone number with its country code.', 400)
        phone = re.sub(r'[\s()\-]', '', phone)
        if not re.fullmatch(r'\+?[1-9]\d{7,14}', phone):
            raise LinkingError('Enter a valid phone number with its country code.', 400)
        phone = '+' + phone.lstrip('+')
        pairing = pairing if isinstance(pairing, dict) else {}
        country_iso = str(pairing.get('country_iso') or '').upper().strip()
        country_name = str(pairing.get('country_name') or '').strip()
        calling_code = re.sub(r'\D', '', str(pairing.get('country_calling_code') or ''))
        national_number = re.sub(r'\D', '', str(pairing.get('national_number') or '')).lstrip('0')
        if not re.fullmatch(r'[A-Z]{2}', country_iso) or not country_name or not re.fullmatch(r'\d{1,4}', calling_code):
            raise LinkingError('Choose a valid country before requesting a pairing code.', 400)
        if not re.fullmatch(r'\d{5,14}', national_number) or phone != f'+{calling_code}{national_number}':
            raise LinkingError('Enter a valid mobile number for the selected country.', 400)
        pairing = dict(phone=phone, country_iso=country_iso, country_name=country_name,
                       country_calling_code=calling_code, national_number=national_number)
    path = session_path(user_id)
    path.mkdir(parents=True, exist_ok=True)
    with worker_lock(path / 'control.lock') as acquired:
        if not acquired:
            raise LinkingError('Another linking action is in progress. Please wait.', 409)
        # A live login browser can accept a phone-pairing request directly.
        # Restarting it here caused the healthy worker to time out during
        # shutdown and returned HTTP 409 to the user.
        if action == 'pair' and _daemon_running(path) and not (path / 'stop.flag').exists():
            request_id = uuid.uuid4().hex
            write_json(path / 'operation.json', dict(
                mode=action, timestamp=time.time(), request_id=request_id,
            ))
            (path / 'pair_code.txt').unlink(missing_ok=True)
            write_json(path / 'phone_request.txt', pairing)
            write_json(path / 'status.json', dict(
                status='pairing_requested',
                detail='Requesting a code for your submitted phone number…',
                timestamp=time.time(),
            ))
            return dict(success=True, status='starting', request_id=request_id,
                        message='Pairing request accepted.')
        remote_unlinked = _request_remote_logout(path) if action == 'disconnect' else None
        _stop(path)
        transient_files = ['qr_code.png', 'pair_code.txt', 'phone_request.txt', 'heartbeat.txt', 'daemon.pid', 'daemon.started',
                           'logout.flag', 'logout_complete.flag', 'logout_failed.flag']
        if action != 'restart':
            transient_files.append('connected.flag')
        for name in transient_files:
            (path / name).unlink(missing_ok=True)
        request_id = uuid.uuid4().hex
        operation = dict(mode=action, timestamp=time.time(), request_id=request_id)
        write_json(path / 'operation.json', operation)
        if action == 'disconnect':
            profile = path / 'user_data'
            if profile.exists():
                if profile.is_symlink() or profile.resolve().parent != path.resolve():
                    raise LinkingError('Invalid WhatsApp profile directory.')
                shutil.rmtree(profile)
            from dashboard.whatsapp_session_store import delete_backup
            delete_backup(user_id)
            from dashboard.models import WhatsAppSocketSession
            WhatsAppSocketSession.objects.filter(user_id=user_id).delete()
            (path / 'socket.token').unlink(missing_ok=True)
            (path / 'inbox.enc').unlink(missing_ok=True)
            (path / 'inbox.key').unlink(missing_ok=True)
            if remote_unlinked:
                detail = 'WhatsApp was disconnected and unlinked from your phone.'
            else:
                detail = 'Cue disconnected locally. If Cue remains under Linked devices, remove it from your phone.'
            write_json(path / 'status.json', dict(status='disconnected', detail=detail))
            return dict(success=True, status='disconnected', message=detail,
                        remote_unlinked=bool(remote_unlinked), request_id=request_id)
        (path / 'stop.flag').unlink(missing_ok=True)
        detail = 'Restoring saved WhatsApp session…' if action == 'restart' else 'Starting WhatsApp…'
        write_json(path / 'status.json', dict(status='initializing', detail=detail, timestamp=time.time()))
        if action == 'pair':
            write_json(path / 'phone_request.txt', pairing)
        script = Path(BASE_DIR) / 'cue' / 'watchers' / 'whatsapp_daemon.py'
        try:
            log = None
            if os.getenv('CUE_WHATSAPP_LOG_STDOUT', '0') != '1':
                log = (path / 'daemon.log').open('a', encoding='utf-8')
            options = dict(cwd=str(BASE_DIR), stdout=log, stderr=subprocess.STDOUT)
            if os.name == 'nt':
                options['creationflags'] = subprocess.CREATE_NO_WINDOW
            else:
                options['start_new_session'] = True
            print(f'[WHATSAPP] Starting {settings.CUE_WHATSAPP_TRANSPORT} worker for user id={user_id}.', flush=True)
            command = [sys.executable, '-u', str(script), str(user_id)]
            if settings.CUE_WHATSAPP_TRANSPORT == 'socket':
                node = shutil.which('node')
                if not node:
                    raise OSError('Node.js is required for WhatsApp socket linking.')
                (path / 'socket.token').write_text(uuid.uuid4().hex + uuid.uuid4().hex)
                command = [node, '--max-old-space-size=96',
                           str(Path(BASE_DIR) / 'whatsapp_bridge' / 'worker.mjs'), str(user_id), str(path)]
            # Serialize admission across users; the recorded PID reserves a slot
            # before another request can launch its worker.
            with worker_lock(path.parent / '.whatsapp-launch.lock') as admitted:
                if not admitted:
                    raise LinkingError('Another WhatsApp session is starting. Retry shortly.', 409)
                limit = settings.CUE_WHATSAPP_MAX_SESSIONS
                if settings.CUE_WHATSAPP_TRANSPORT != 'socket':
                    limit = max(1, limit)
                # Zero disables the account cap for socket connections. Each
                # user's own control lock still prevents duplicate workers.
                if limit > 0:
                    active = sum(_daemon_running(item) for item in path.parent.glob('whatsapp_session_*') if item.is_dir())
                    if active >= limit:
                        detail = ('All WhatsApp connection slots on this server are in use. '
                                  'The server administrator can adjust the connection limit.')
                        write_json(path / 'status.json', dict(status='error', detail=detail))
                        raise LinkingError(detail, 409)
                child = subprocess.Popen(command, **options)
                write_process_record(path / 'daemon.pid', child.pid)
            if log:
                log.close()
            if child.poll() is not None:
                raise OSError('Worker exited during startup.')
        except LinkingError:
            if log and not log.closed:
                log.close()
            raise
        except OSError as exc:
            if 'log' in locals() and log and not log.closed:
                log.close()
            write_json(path / 'status.json', dict(status='error', detail='Could not start WhatsApp.'))
            raise LinkingError('Could not start WhatsApp. Check the worker log and retry.') from exc
        return dict(success=True, status='starting', request_id=request_id,
                    message='Pairing request accepted.' if action == 'pair' else 'WhatsApp is starting.')
