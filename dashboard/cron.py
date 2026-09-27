"""Authenticated HTTP entry point for hosts without background workers."""
import os
import secrets

from django.db import OperationalError
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from dashboard.email_scanner import worker_tick
from dashboard.native_push import (
    dispatch_due_native_pushes,
    dispatch_meeting_native_pushes,
)
from dashboard.push_notifications import dispatch_due_pushes, dispatch_meeting_pushes


def _authorized(request):
    expected = os.getenv('CUE_CRON_TOKEN', '')
    supplied = request.headers.get('Authorization', '')
    if not expected or not supplied.startswith('Bearer '):
        return False
    return secrets.compare_digest(supplied[7:], expected)


@csrf_exempt
@require_POST
def cron_tick(request):
    """Deliver due alerts and scan connected email accounts once."""
    if not _authorized(request):
        return JsonResponse({'error': 'unauthorized'}, status=401)

    try:
        web_alarms = dispatch_due_pushes()
        web_updates = dispatch_meeting_pushes()
        native_alarms = dispatch_due_native_pushes()
        native_updates = dispatch_meeting_native_pushes()
        found, scan_errors = worker_tick()
    except OperationalError:
        return JsonResponse({'error': 'database unavailable'}, status=503)

    return JsonResponse({
        'status': 'ok',
        'web_alarms': web_alarms,
        'web_updates': web_updates,
        'native_alarms': native_alarms,
        'native_updates': native_updates,
        'events_found': found,
        'scan_errors': len(scan_errors),
    })
