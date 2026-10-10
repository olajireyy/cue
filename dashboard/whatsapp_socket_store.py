"""Save only changed keys to Postgres; retain legacy snapshots for restoration."""
import hashlib
import json
import threading
import time

from django.db import transaction
from django.utils import timezone

from dashboard.credential_crypto import decrypt_bytes, encrypt_bytes
from dashboard.models import WhatsAppSocketRecord, WhatsAppSocketSession


class WriteMetrics:
    """Process-local payload counters, not a billing meter. Never log state."""
    def __init__(self):
        self.lock = threading.Lock()
        self.started = self.last_log = time.monotonic()
        self.totals = {'full_writes': 0, 'delta_writes': 0, 'queue_writes': 0, 'encrypted_payload_bytes': 0}

    def record(self, mode, size):
        with self.lock:
            self.totals[f'{mode}_writes'] += 1
            self.totals['encrypted_payload_bytes'] += size
            now = time.monotonic()
            if now - self.last_log >= 60:
                print('[BANDWIDTH] whatsapp_db ' + json.dumps({
                    **self.totals, 'elapsed_seconds': round(now - self.started),
                }), flush=True)
                self.last_log = now


metrics = WriteMetrics()


def restore_state(user_id):
    with transaction.atomic():
        saved = WhatsAppSocketSession.objects.select_for_update().filter(user_id=user_id).first()
        if not saved:
            return None
        state = decrypt_bytes(saved.encrypted_state).decode('utf-8')
        records = list(saved.records.values_list('encrypted_record', flat=True))
        if not records:
            return state
        decoded = json.loads(state)
        for encrypted in records:
            record = json.loads(decrypt_bytes(encrypted))
            if record['kind'] == 'creds':
                decoded['creds'] = record['value']
            else:
                values = decoded['keys'].setdefault(record['type'], {})
                if record['value'] is None:
                    values.pop(record['id'], None)
                else:
                    values[record['id']] = record['value']
        return json.dumps(decoded, separators=(',', ':'))


def save_snapshot(user_id, state):
    encrypted = encrypt_bytes(state.encode('utf-8'))
    with transaction.atomic():
        # UPSERT locks the session, serializing against patches/restoration.
        WhatsAppSocketSession.objects.bulk_create([
            WhatsAppSocketSession(user_id=user_id, encrypted_state=encrypted),
        ], update_conflicts=True, unique_fields=['user'], update_fields=['encrypted_state', 'updated_at'])
        WhatsAppSocketRecord.objects.filter(session__user_id=user_id).delete()
    metrics.record('full', len(encrypted))


def save_changes(user_id, changes):
    keys = changes.get('keys', {})
    creds = changes.get('creds')
    if not isinstance(keys, dict) or ('creds' in changes and
            (not isinstance(creds, dict) or creds.get('registered') is not True)):
        raise ValueError('Invalid state changes')
    records = []
    if creds is not None:
        records.append((['creds'], {'kind': 'creds', 'value': creds}))
    for key_type, values in keys.items():
        if not isinstance(values, dict):
            raise ValueError('Invalid key changes')
        for key_id, value in values.items():
            records.append((['key', key_type, key_id], {
                'kind': 'key', 'type': key_type, 'id': key_id, 'value': value,
            }))
    rows = [WhatsAppSocketRecord(
        key_hash=hashlib.sha256(json.dumps(identity, separators=(',', ':')).encode()).hexdigest(),
        encrypted_record=encrypt_bytes(json.dumps(record, separators=(',', ':')).encode()),
    ) for identity, record in records]
    with transaction.atomic():
        # Lock only the ID. Never fetch or resend the large baseline snapshot.
        saved = WhatsAppSocketSession.objects.select_for_update().only('id').filter(user_id=user_id).first()
        if not saved:
            return False
        for row in rows:
            row.session_id = saved.pk
        if rows:
            WhatsAppSocketRecord.objects.bulk_create(rows, update_conflicts=True,
                unique_fields=['session', 'key_hash'], update_fields=['encrypted_record'])
            WhatsAppSocketSession.objects.filter(pk=saved.pk).update(updated_at=timezone.now())
    if rows:
        metrics.record('delta', sum(len(row.encrypted_record) for row in rows))
    return True


def restore_queue(user_id):
    saved = WhatsAppSocketSession.objects.filter(user_id=user_id).only('encrypted_queue').first()
    if not saved or not saved.encrypted_queue:
        return []
    try:
        raw = decrypt_bytes(saved.encrypted_queue).decode('utf-8')
        decoded = json.loads(raw)
        return decoded if isinstance(decoded, list) else []
    except (ValueError, json.JSONDecodeError):
        return []


def save_queue(user_id, queue):
    if not isinstance(queue, list):
        raise ValueError('Invalid queue payload')
    if len(queue) > 1000:
        raise ValueError('Queue capacity exceeded')
    for item in queue:
        if not isinstance(item, dict) or 'id' not in item or 'text' not in item:
            raise ValueError('Invalid queue item')
    serialized = json.dumps(queue, separators=(',', ':')).encode('utf-8')
    if len(serialized) > 4 * 1024 * 1024:
        raise ValueError('Queue byte limit reached')
    encrypted = encrypt_bytes(serialized) if queue else ''
    with transaction.atomic():
        saved = WhatsAppSocketSession.objects.select_for_update().only('id', 'encrypted_queue').filter(user_id=user_id).first()
        if not saved:
            return False
        if not queue and not saved.encrypted_queue:
            return True
        WhatsAppSocketSession.objects.filter(pk=saved.pk).update(
            encrypted_queue=encrypted,
            updated_at=timezone.now(),
        )
    metrics.record('queue', len(encrypted))
    return True

