"""Remote delivery for native alarms that were not scheduled on the device."""
import base64
import json
import logging
import os
import time
from datetime import timedelta
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from django.conf import settings
from django.utils import timezone

from dashboard.models import Alarm, MeetingNotification, NativePushDevice, UserPreference, _to_aware_dt, iso_datetime
from dashboard.services import local_now
from dashboard.alarm_options import effective_options, event_countdown, SOUNDS
from dashboard.discovery_notifications import actionable, owner, content, prepare_repeats, delivery_allowed
from django.db import transaction

logger = logging.getLogger(__name__)


def _b64(value):
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode('ascii')


def _firebase_app():
    import firebase_admin
    try:
        return firebase_admin.get_app()
    except ValueError:
        service_account = os.getenv('CUE_FIREBASE_SERVICE_ACCOUNT_JSON', '').strip()
        if service_account:
            from firebase_admin import credentials
            return firebase_admin.initialize_app(credentials.Certificate(json.loads(service_account)))
        return firebase_admin.initialize_app()


def _apns_jwt():
    key_path = os.getenv('CUE_APNS_KEY_PATH')
    key_id = os.getenv('CUE_APNS_KEY_ID')
    team_id = os.getenv('CUE_APNS_TEAM_ID')
    if not all((key_path, key_id, team_id)):
        raise RuntimeError('APNs credentials are not configured')
    header = _b64(json.dumps({'alg': 'ES256', 'kid': key_id}, separators=(',', ':')).encode())
    claims = _b64(json.dumps({'iss': team_id, 'iat': int(time.time())}, separators=(',', ':')).encode())
    signing_input = f'{header}.{claims}'.encode('ascii')
    key = serialization.load_pem_private_key(Path(key_path).read_bytes(), password=None)
    der = key.sign(signing_input, ec.ECDSA(hashes.SHA256()))
    r, s = utils.decode_dss_signature(der)
    return f'{header}.{claims}.{_b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))}'


def send_native_push(device, alarm, pref):
    """Return True only when the provider accepted this alert."""
    reminder = alarm.kind == 'reminder'
    source = alarm.meeting.source_message
    raw = (source.body if source and source.body else alarm.meeting.original_message) or ''
    cleaned = ' '.join(raw.split())
    excerpt = cleaned[:420].rstrip() + ('…' if len(cleaned) > 420 else '')
    from dashboard.discovery_notifications import meeting_excerpt, _short
    quote = f' · “{meeting_excerpt(alarm.meeting, 85)}”' if meeting_excerpt(alarm.meeting, 85) else ''
    title = f"{event_countdown(alarm.meeting.starts_at) if alarm.kind != 'alarm' else 'Alarm now'} · {alarm.meeting.display_title}"
    body = _short((alarm.meeting.source_caption + ' · ' if alarm.meeting.source_caption else '') + alarm.meeting.starts_at_display + (f' · {alarm.meeting.location}' if alarm.meeting.location else '') + quote, 280)
    options = effective_options(alarm.meeting, pref)
    sound_key = options['notification_sound' if reminder else 'alarm_sound']
    sound = (f'cue_{sound_key}.wav' if sound_key in SOUNDS else 'default') if options['sound_enabled'] and (not reminder or options['notification_duration_seconds']>0) else None
    if device.platform == 'android':
        from firebase_admin import messaging
        _firebase_app()
        message = messaging.Message(
            token=device.token,
            data={
                'title': title, 'body': body,
                'cue_notification_type': alarm.kind,
                'cue_alarm_id': str(alarm.pk),
                'cue_event_title': alarm.meeting.display_title,
                'cue_event_source': alarm.meeting.source_caption[:180],
                'cue_event_location': (alarm.meeting.location or '')[:200],
                'cue_event_details': excerpt,
                'cue_meeting_id': str(alarm.meeting_id),
                'cue_retry_count': str(alarm.automatic_snooze_count),
                'cue_alarm_at': str(int(alarm.remind_at.timestamp() * 1000)),
                'duration': str(options['alarm_duration_seconds']),
                'notification_duration': str(options['notification_duration_seconds']),
                'max_retries': str(options['missed_alarm_retries']),
                'vibrate': str(options['vibration_enabled']).lower(),
                'cue_event_at': str(int(alarm.meeting.starts_at.timestamp()*1000)),
                'cue_user_id': str(device.user_id),
                'repeat_chime': 'true' if not reminder and options['repeat_chime'] else 'false',
                'immersive_alarm': 'true' if not reminder and options['immersive_alarm'] else 'false',
                'url': f'/schedule?meeting={alarm.meeting_id}',
                'snooze_minutes': str(options['snooze_minutes']),
                'sound': sound_key if sound else 'silent',
            },
            android=messaging.AndroidConfig(
                priority='high',
                ttl=timedelta(hours=1),
            ),
        )
        messaging.send(message)
        return True
    import httpx
    host = 'api.sandbox.push.apple.com' if os.getenv('CUE_APNS_SANDBOX') == '1' else 'api.push.apple.com'
    aps = {'alert': {'title': title, 'body': body}, 'interruption-level': 'time-sensitive'}
    aps['category'] = 'cue-reminder' if reminder else 'cue-heads-up' if alarm.kind == 'heads_up' else 'cue-alarm'
    if sound:
        aps['sound'] = sound
    with httpx.Client(http2=True, timeout=10) as client:
        response = client.post(
            f'https://{host}/3/device/{device.token}',
            headers={
                'authorization': f'bearer {_apns_jwt()}',
                'apns-topic': os.getenv('CUE_APNS_BUNDLE_ID', 'app.cue.reminders'),
                'apns-push-type': 'alert',
                'apns-priority': '10',
                'apns-expiration': str(int(time.time()) + 3600),
                'apns-collapse-id': f'cue-{alarm.pk}',
            },
            json={'aps': aps, 'cue_alarm_id': alarm.pk, 'cue_meeting_id': alarm.meeting_id, 'url': f'/schedule?meeting={alarm.meeting_id}'},
        )
    response.raise_for_status()
    return True


def dispatch_due_native_pushes(now=None):
    now = now or local_now()
    alarms = Alarm.objects.filter(
        meeting__status='confirmed', triggered=0, native_sent_at__isnull=True,
        remind_at__lte=_to_aware_dt(now),
    ).select_related('meeting', 'meeting__user')
    count = 0
    for alarm in alarms:
        starts_at = alarm.meeting.starts_at_dt
        if alarm.remind_at_dt < now - timedelta(minutes=15):
            alarm.native_sent_at = timezone.now()
            alarm.save(update_fields=['native_sent_at'])
            continue
        devices = list(NativePushDevice.objects.filter(user=alarm.meeting.user, is_active=True))
        if not devices:
            continue
        pref = UserPreference.objects.filter(user=alarm.meeting.user).first()
        all_handled = True
        for device in devices:
            alarm_time = iso_datetime(alarm.remind_at)
            already_delivered = device.delivered_alarms.get(str(alarm.pk)) == alarm_time
            scheduled_on_device = device.scheduled_alarms.get(str(alarm.pk)) == alarm_time
            # Keep the Android fallback for older/unsynchronized installs.
            # New Android clients deduplicate locally owned revisions.
            if already_delivered or (scheduled_on_device and device.platform != 'android'):
                continue
            try:
                send_native_push(device, alarm, pref)
            except Exception as error:
                all_handled = False
                logger.warning('Native push failed for device id=%s: %s', device.pk, error)
                continue
            device.delivered_alarms = {**device.delivered_alarms, str(alarm.pk): alarm_time}
            if len(device.delivered_alarms) > 128:
                device.delivered_alarms = dict(list(device.delivered_alarms.items())[-128:])
            device.last_success_at = timezone.now()
            device.save(update_fields=['delivered_alarms', 'last_success_at', 'updated_at'])
            count += 1
        if all_handled:
            alarm.native_sent_at = timezone.now()
            alarm.save(update_fields=['native_sent_at'])
    return count


def send_native_meeting_push(device, update):
    title, body, url = content(update)
    alarm_set = update.kind == 'alarm_set'
    options = effective_options(update.meeting if update.meeting_id else None,
                                UserPreference.objects.filter(user=owner(update)).first())
    data = {
        'cue_notification_type': update.kind,
        'cue_notification_id': str(update.pk),
        'cue_notice_sequence': str(update.repeat_sequence),
        'cue_user_id': str(device.user_id),
        'cue_meeting_id': str(update.meeting_id or ''),
        'cue_message_id': str(update.message_id or ''),
        'sound': options['notification_sound'] if options['sound_enabled'] and options['notification_duration_seconds']>0 else 'silent',
        'notification_duration': str(options['notification_duration_seconds']),
        'vibrate': str(options['vibration_enabled']).lower(),
        'url': url,
    }
    if device.platform == 'android':
        from firebase_admin import messaging
        _firebase_app()
        messaging.send(messaging.Message(
            token=device.token,
            data={**data, 'title': title, 'body': body},
            android=messaging.AndroidConfig(
                priority='high', ttl=timedelta(hours=6),
            ),
        ))
        return True
    import httpx
    host = 'api.sandbox.push.apple.com' if os.getenv('CUE_APNS_SANDBOX') == '1' else 'api.push.apple.com'
    with httpx.Client(http2=True, timeout=10) as client:
        response = client.post(
            f'https://{host}/3/device/{device.token}',
            headers={
                'authorization': f'bearer {_apns_jwt()}',
                'apns-topic': os.getenv('CUE_APNS_BUNDLE_ID', 'app.cue.reminders'),
                'apns-push-type': 'alert', 'apns-priority': '10',
                'apns-expiration': str(int(time.time()) + 21600),
                'apns-collapse-id': f'cue-update-{update.pk}',
            },
            json={
                'aps': {
                    'alert': {'title': title, 'body': body},
                    **({'sound': (f"cue_{options['notification_sound']}.wav" if options['notification_sound'] in SOUNDS else "default")} if options['sound_enabled'] and options['notification_duration_seconds']>0 else {}),
                    'category': 'cue-meeting' if not alarm_set else 'cue-alarm-set',
                    'interruption-level': 'active',
                },
                **data,
            },
        )
    response.raise_for_status()
    return True


def dispatch_meeting_native_pushes(now=None, notification_ids=None, *, prepare=True):
    """Remember provider acceptance per device, including when another device fails."""
    now = now or local_now()
    if notification_ids is None and prepare:
        prepare_repeats(now)
    pending = MeetingNotification.objects.filter(native_sent_at__isnull=True)
    if notification_ids is not None:
        pending = pending.filter(pk__in=notification_ids)
    from dashboard.discovery_notifications import with_recipients
    pending = with_recipients(pending, NativePushDevice)
    ids = list(pending.order_by('created_at').values_list('pk', flat=True)[:100])
    sent = 0
    for update_id in ids:
        with transaction.atomic():
            update = MeetingNotification.objects.select_for_update(of=('self',)).select_related('meeting', 'message').get(pk=update_id)
            if update.native_sent_at: continue
            if not delivery_allowed(update, now):
                update.native_sent_at = timezone.now()
                update.save(update_fields=['native_sent_at'])
                continue
            devices = list(NativePushDevice.objects.filter(user=owner(update), is_active=True))
            delivered = set(update.native_delivered)
            for device in devices:
                if device.pk in delivered: continue
                try:
                    if send_native_meeting_push(device, update):
                        delivered.add(device.pk)
                        update.native_delivered = sorted(delivered)
                        update.repeat_started_at = update.repeat_started_at or _to_aware_dt(now)
                        update.save(update_fields=['native_delivered', 'repeat_started_at'])
                        sent += 1
                except Exception:
                    logger.warning('Native discovery delivery deferred for device id=%s', device.pk)
            if devices and all(device.pk in delivered for device in devices):
                update.native_sent_at = timezone.now()
                update.save(update_fields=['native_sent_at'])
    return sent


def notify_alarm_state(user_id):
    """Best-effort invalidation; authoritative state is fetched with the device session."""
    if not os.getenv('CUE_FIREBASE_SERVICE_ACCOUNT_JSON'):
        return
    try:
        from firebase_admin import messaging
        _firebase_app()
        tokens = list(NativePushDevice.objects.filter(user_id=user_id, platform='android', is_active=True).values_list('token', flat=True)[:20])
        if tokens:
            messaging.send_each_for_multicast(messaging.MulticastMessage(
                tokens=tokens, data={'cue_notification_type': 'alarm_state', 'cue_user_id': str(user_id)},
                android=messaging.AndroidConfig(priority='normal', collapse_key='cue-alarm-state', ttl=timedelta(minutes=5))))
    except Exception:
        logger.warning('Alarm state push unavailable; devices will reconcile on return')
