"""Loopback-only persistence and ingestion boundary for Node WhatsApp workers."""
from datetime import datetime, timezone
import json
import logging
import secrets
import threading

from django.db import close_old_connections, connections, transaction
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from dashboard.models import MeetingNotification, WhatsAppSocketSession
from dashboard.services import ingest_whatsapp_message
from dashboard.whatsapp_linking import session_path
from dashboard.whatsapp_socket_store import (
    restore_state, restore_queue, save_snapshot, save_changes, save_queue
)


logger = logging.getLogger(__name__)


def _deliver_new_notices(ids):
    """Send new WhatsApp discoveries without waiting for the minute cron tick."""
    close_old_connections()
    try:
        from dashboard.native_push import dispatch_meeting_native_pushes
        from dashboard.push_notifications import dispatch_meeting_pushes
        for dispatch in (dispatch_meeting_native_pushes, dispatch_meeting_pushes):
            try:
                dispatch(notification_ids=ids)
            except Exception:
                # A native failure should not prevent browser delivery, or vice versa.
                # The periodic cron dispatcher retries remaining recipients.
                logger.exception('Immediate WhatsApp notification delivery failed.')
    finally:
        connections.close_all()


def _queue_new_notices(result):
    if result.duplicate or result.message is None:
        return
    meetings = [meeting.pk for meeting in result.meetings]
    filters = Q(message_id=result.message.pk)
    if meetings:
        filters |= Q(meeting_id__in=meetings)
    ids = list(MeetingNotification.objects.filter(filters).values_list('pk', flat=True)[:100])
    if ids:
        transaction.on_commit(lambda: threading.Thread(
            target=_deliver_new_notices, args=(ids,), daemon=True,
            name='cue-whatsapp-notices').start())


@csrf_exempt
def socket_event(request, user_id):
    # Never trust forwarded addresses here: this endpoint is only called from
    # the child process on the same machine, with a per-user rotating token.
    if request.META.get('REMOTE_ADDR') not in ('127.0.0.1', '::1'):
        return JsonResponse({'error': 'unauthorized'}, status=401)
    try:
        token = (session_path(user_id) / 'socket.token').read_text().strip()
    except OSError:
        token = ''
    if not token or not secrets.compare_digest(request.headers.get('Authorization', ''), f'Bearer {token}'):
        return JsonResponse({'error': 'unauthorized'}, status=401)
    if request.method == 'GET':
        try:
            state = restore_state(user_id)
            queue = restore_queue(user_id)
        except ValueError:
            return JsonResponse({'error': 'Cannot restore saved WhatsApp keys.',
                                 'code': 'session_unreadable'}, status=503)
        return JsonResponse({'state': state, 'queue': queue})
    if request.method == 'DELETE':
        WhatsAppSocketSession.objects.filter(user_id=user_id).delete()
        return JsonResponse({'success': True})
    if request.method not in ('PUT', 'PATCH', 'POST'):
        return JsonResponse({'error': 'method not allowed'}, status=405)
    if len(request.body) > 5 * 1024 * 1024:
        return JsonResponse({'error': 'payload too large'}, status=413)
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError()
        if request.method == 'PUT':
            if 'queue' in data:
                queue = data['queue']
                if not isinstance(queue, list) or len(queue) > 1000:
                    raise ValueError()
                if not save_queue(user_id, queue):
                    return JsonResponse({'error': 'Session missing. Link WhatsApp again.'}, status=409)
            if 'state' in data:
                state = data.get('state')
                decoded = json.loads(state)
                if not isinstance(decoded, dict) or not isinstance(decoded.get('creds'), dict) or not isinstance(decoded.get('keys'), dict):
                    raise ValueError()
                # Do not retain unlinked login attempts for automatic restoration.
                if decoded['creds'].get('registered'):
                    save_snapshot(user_id, state)
            if 'queue' not in data and 'state' not in data:
                raise ValueError()
        elif request.method == 'PATCH':
            if not save_changes(user_id, data):
                return JsonResponse({'error': 'Session missing. Link WhatsApp again.'}, status=409)
        else:
            text, sender, identity = data['text'], data['sender'], data['id']
            group = data.get('group', '')
            is_edit = bool(data.get('is_edit', False))
            if not all(isinstance(value, str) for value in (text, sender, identity, group)):
                raise ValueError()
            if not text.strip() or not sender or not identity or len(text) > 65536 or len(sender) > 255 or len(identity) > 255 or len(group) > 255:
                raise ValueError()
            sent_at = datetime.fromtimestamp(float(data['timestamp']), tz=timezone.utc)
            result = ingest_whatsapp_message(user_id, sender, text, group, sent_at, identity, is_edit=is_edit)
            _queue_new_notices(result)
    except (ValueError, KeyError, TypeError, OverflowError, OSError):
        return JsonResponse({'error': 'invalid payload'}, status=400)
    return JsonResponse({'success': True})
