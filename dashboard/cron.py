"""Authenticated HTTP entry point for hosts without background workers."""
import logging
import os
import secrets
import threading
import time
from contextlib import contextmanager

from django.db import close_old_connections, connection, connections
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from dashboard.email_scanner import worker_tick
from dashboard.native_push import (
    dispatch_due_native_pushes,
    dispatch_meeting_native_pushes,
)
from dashboard.push_notifications import dispatch_due_pushes, dispatch_meeting_pushes

logger = logging.getLogger(__name__)


@contextmanager
def _database_tick_lock():
    """Coordinate hosted cron workers through their shared PostgreSQL server."""
    if connection.vendor != 'postgresql':
        yield True
        return
    lock_id = 0x43554543524F4E  # CUECRON; stable across all Cue instances.
    # A separate, short-lived connection pins one pooled server transaction.
    # Application writes keep their own transactions and provider failures do
    # not roll back previously recorded deliveries. Closing releases the lock.
    import psycopg
    params = connection.get_connection_params()
    params.pop('autocommit', None)
    with psycopg.connect(**params, autocommit=False) as lock_connection:
        with lock_connection.cursor() as cursor:
            cursor.execute('SELECT pg_try_advisory_xact_lock(%s)', [lock_id])
            acquired = cursor.fetchone()[0]
        yield acquired


class CronRunner:
    """Run one bounded background tick at a time for short-timeout schedulers."""

    def __init__(self, email_interval=None, clock=None):
        self.email_interval = email_interval or max(
            60, int(os.getenv('CUE_EMAIL_SCAN_INTERVAL_SECONDS', '300')),
        )
        self._lock = threading.Lock()
        self._last_email_scan = 0.0
        self._clock = clock or time.monotonic

    def queue(self):
        if not self._lock.acquire(blocking=False):
            return False
        try:
            threading.Thread(target=self._run, name='cue-cron-tick', daemon=True).start()
        except Exception:
            self._lock.release()
            raise
        return True

    def _run(self):
        close_old_connections()
        try:
            with _database_tick_lock() as acquired:
                if not acquired:
                    logger.info('Cron tick skipped: another process owns the database lock.')
                    return
                web_alarms = dispatch_due_pushes()
                web_updates = dispatch_meeting_pushes()
                native_alarms = dispatch_due_native_pushes()
                native_updates = dispatch_meeting_native_pushes(prepare=False)
                now = self._clock()
                events_found, scan_errors = 0, []
                if now - self._last_email_scan >= self.email_interval:
                    # Set before scanning so a failed inbox does not get retried
                    # every minute and repeatedly consume database/network time.
                    self._last_email_scan = now
                    events_found, scan_errors = worker_tick()
                    # Include newly scanned notices in this tick, including incomplete messages.
                    web_updates += dispatch_meeting_pushes(prepare=False)
                    native_updates += dispatch_meeting_native_pushes(prepare=False)
                logger.info(
                    'Cron tick complete web_alarms=%s web_updates=%s native_alarms=%s '
                    'native_updates=%s events_found=%s scan_errors=%s',
                    web_alarms, web_updates, native_alarms, native_updates,
                    events_found, len(scan_errors),
                )
        except Exception:
            logger.exception('Cron tick failed.')
        finally:
            try:
                connections.close_all()
            finally:
                self._lock.release()


cron_runner = CronRunner()


def _authorized(request):
    expected = os.getenv('CUE_CRON_TOKEN', '')
    supplied = request.headers.get('Authorization', '')
    if not expected or not supplied.startswith('Bearer '):
        return False
    return secrets.compare_digest(supplied[7:], expected)


@csrf_exempt
@require_POST
def cron_tick(request):
    """Queue delivery work and answer before an external scheduler times out."""
    if not _authorized(request):
        return JsonResponse({'error': 'unauthorized'}, status=401)

    queued = cron_runner.queue()
    return JsonResponse({
        'status': 'queued' if queued else 'already_running',
    }, status=202 if queued else 200)
