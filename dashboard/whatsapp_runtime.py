"""Resource boundaries for browser workers sharing a host with Django."""
from contextlib import contextmanager
from pathlib import Path

from django.conf import settings

from dashboard.worker_lock import worker_lock


def browser_unavailable_reason():
    if settings.CUE_WHATSAPP_TRANSPORT == 'socket':
        return ''
    if not settings.CUE_WHATSAPP_BROWSER_ENABLED:
        return ('WhatsApp browser linking is disabled on this server. Configure '
                'the socket transport for browser-free online linking.')
    # Render exposes the container limit through cgroups. A V8 heap flag does
    # not limit total Chromium RSS, its subprocesses, or the Python worker.
    for filename in ('/sys/fs/cgroup/memory.max',
                     '/sys/fs/cgroup/memory/memory.limit_in_bytes'):
        try:
            limit = int(Path(filename).read_text().strip())
        except (OSError, ValueError):
            continue
        if 0 < limit <= 512 * 1024 * 1024:
            return ('WhatsApp browser linking is unavailable on this 512 MB host. '
                    'Django and Chromium share its memory limit. Move this service '
                    'to a larger always-on instance before enabling WhatsApp.')
    return ''


@contextmanager
def browser_slot(root):
    """Hold an OS lock for the entire browser lifetime, across all user IDs."""
    for index in range(max(1, settings.CUE_WHATSAPP_MAX_SESSIONS)):
        with worker_lock(Path(root) / f'.whatsapp-browser-{index}.lock') as acquired:
            if acquired:
                yield True
                return
    yield False
