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
    title = f'Alarm now · {alarm.meeting.title}'
    body = alarm.meeting.starts_at_display + (f' · {alarm.meeting.location}' if alarm.meeting.location else '') + '. Tap to snooze or dismiss.'
    sound_key = pref.alarm_sound if pref and pref.alarm_sound in ("morning", "crystal", "cue", "soft", "urgent") else "morning"
    sound = f'cue_{sound_key}.wav'
    if pref and not pref.sound_enabled:
        sound = None
    if device.platform == 'android':
        from firebase_admin import messaging
        _firebase_app()
        message = messaging.Message(
            token=device.token,
            data={
                'title': title, 'body': body,
                'cue_notification_type': 'alarm',
                'cue_alarm_id': str(alarm.pk),
                'cue_meeting_id': str(alarm.meeting_id),
                'cue_retry_count': str(alarm.automatic_snooze_count),
                'cue_alarm_at': str(int(alarm.remind_at.timestamp() * 1000)),
                'cue_user_id': str(device.user_id),
                'repeat_chime': 'false' if pref and not pref.repeat_chime else 'true',
                'url': f'/schedule?meeting={alarm.meeting_id}',
                'snooze_minutes': str(pref.snooze_minutes if pref else 5),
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
            json={'aps': aps, 'cue_alarm_id': alarm.pk},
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
        if starts_at and starts_at < now - timedelta(minutes=15):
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
    meeting = update.meeting
    alarm_set = update.kind == 'alarm_set'
    title = f'Alarm set · {meeting.title}' if alarm_set else f'Needs review · {meeting.title}'
    body = f'Reminder ready for {meeting.starts_at_display}.' if alarm_set else f'{meeting.starts_at_display}. Review it to set an alarm.'
    url = f'/schedule?meeting={meeting.pk}' if alarm_set else f'/inbox?meeting={meeting.pk}'
    data = {
        'cue_notification_type': update.kind,
        'cue_meeting_id': str(meeting.pk),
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
                'apns-collapse-id': f'cue-meeting-{meeting.pk}',
            },
            json={
                'aps': {
                    'alert': {'title': title, 'body': body},
                    'sound': 'default',
                    'category': 'cue-meeting' if not alarm_set else 'cue-open',
                    'interruption-level': 'active',
                },
                **data,
            },
        )
    response.raise_for_status()
    return True


def dispatch_meeting_native_pushes(now=None):
    """Deliver queued detection and automatic-alarm updates to native devices."""
    now = now or local_now()
    updates = MeetingNotification.objects.filter(native_sent_at__isnull=True).select_related(
        'meeting', 'meeting__user'
    ).order_by('created_at')[:100]
    sent = 0
    for update in updates:
        meeting = update.meeting
        if meeting.status == 'dismissed' or (meeting.starts_at_dt and meeting.starts_at_dt < now):
            update.native_sent_at = timezone.now()
            update.save(update_fields=['native_sent_at'])
            continue
        devices = list(NativePushDevice.objects.filter(user=meeting.user, is_active=True))
        if not devices:
            continue
        delivered = True
        for device in devices:
            try:
                send_native_meeting_push(device, update)
                device.last_success_at = timezone.now()
                device.save(update_fields=['last_success_at', 'updated_at'])
                sent += 1
            except Exception as error:
                delivered = False
                logger.warning('Native meeting update failed for device id=%s: %s', device.pk, error)
        if delivered:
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
