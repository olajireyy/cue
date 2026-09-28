"""Loopback-only persistence and ingestion boundary for Node WhatsApp workers."""
from datetime import datetime, timezone
import json
import secrets

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from dashboard.credential_crypto import decrypt_bytes, encrypt_bytes
from dashboard.models import WhatsAppSocketSession
from dashboard.services import ingest_whatsapp_message
from dashboard.whatsapp_linking import session_path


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
        saved = WhatsAppSocketSession.objects.filter(user_id=user_id).first()
        try:
            state = decrypt_bytes(saved.encrypted_state).decode('utf-8') if saved else None
        except ValueError:
            return JsonResponse({'error': 'Cannot restore keys. Check CUE_CREDENTIAL_KEY.'}, status=503)
        return JsonResponse({'state': state})
    if request.method == 'DELETE':
        WhatsAppSocketSession.objects.filter(user_id=user_id).delete()
        return JsonResponse({'success': True})
    if request.method not in ('PUT', 'POST'):
        return JsonResponse({'error': 'method not allowed'}, status=405)
    if len(request.body) > 2 * 1024 * 1024:
        return JsonResponse({'error': 'payload too large'}, status=413)
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError()
        if request.method == 'PUT':
            state = data.get('state')
            decoded = json.loads(state)
            if not isinstance(decoded, dict) or not isinstance(decoded.get('creds'), dict) or not isinstance(decoded.get('keys'), dict):
                raise ValueError()
            # Do not retain unlinked login attempts for automatic restoration.
            if decoded['creds'].get('registered'):
                # Atomic UPSERT: update_or_create first downloads the entire
                # old encrypted session. Never return that blob on a save.
                WhatsAppSocketSession.objects.bulk_create([
                    WhatsAppSocketSession(user_id=user_id,
                                          encrypted_state=encrypt_bytes(state.encode('utf-8'))),
                ], update_conflicts=True, unique_fields=['user'],
                    update_fields=['encrypted_state', 'updated_at'])
        else:
            text, sender, identity = data['text'], data['sender'], data['id']
            group = data.get('group', '')
            if not all(isinstance(value, str) for value in (text, sender, identity, group)):
                raise ValueError()
            if not text.strip() or not sender or not identity or len(text) > 65536 or len(sender) > 255 or len(identity) > 255 or len(group) > 255:
                raise ValueError()
            sent_at = datetime.fromtimestamp(float(data['timestamp']), tz=timezone.utc)
            ingest_whatsapp_message(user_id, sender, text, group, sent_at, identity)
    except (ValueError, KeyError, TypeError, OverflowError, OSError):
        return JsonResponse({'error': 'invalid payload'}, status=400)
    return JsonResponse({'success': True})
