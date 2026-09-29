"""Web Push subscriptions and delivery for alarms that fire while Cue is closed."""
import base64
import json
import logging
import os
from datetime import timedelta
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.conf import settings
from django.utils import timezone
from pywebpush import WebPushException, webpush
from py_vapid import VapidException
from requests.exceptions import RequestException

from dashboard.models import Alarm, MeetingNotification, PushSubscription, UserPreference, _to_aware_dt
from dashboard.services import local_now

logger = logging.getLogger(__name__)


def _local_vapid_paths():
    root = Path(os.getenv('CUE_DATA_DIR', settings.BASE_DIR)) / '.cue-secrets'
    return root / 'vapid_private.pem', root / 'vapid_public.txt'


def get_vapid_config(create=False):
    """Load production VAPID env values or a stable local development keypair."""
    if settings.VAPID_PRIVATE_KEY and settings.VAPID_PUBLIC_KEY:
        return settings.VAPID_PRIVATE_KEY, settings.VAPID_PUBLIC_KEY
    # Render's filesystem is ephemeral. Never silently create deployment keys
    # that invalidate every subscription when the instance is replaced.
    if not settings.DEBUG or settings.VAPID_PRIVATE_KEY or settings.VAPID_PUBLIC_KEY:
        return None, None
    private_path, public_path = _local_vapid_paths()
    if private_path.exists() and public_path.exists():
        return str(private_path), public_path.read_text(encoding='ascii').strip()
    if not create:
        return None, None
    private_path.parent.mkdir(parents=True, exist_ok=True)
    private_key = ec.generate_private_key(ec.SECP256R1())
    private_path.write_bytes(private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    ))
    point = private_key.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    public_key = base64.urlsafe_b64encode(point).rstrip(b'=').decode('ascii')
    public_path.write_text(public_key, encoding='ascii')
    return str(private_path), public_key


def _payload(alarm):
    meeting = alarm.meeting
    pref = UserPreference.objects.filter(user=meeting.user).first()
    starts_at = meeting.starts_at_dt
    minutes = max(0, int((starts_at - local_now()).total_seconds() / 60)) if starts_at else 0
    return json.dumps({
        'alarm_id': alarm.pk,
        'notification_type': 'alarm',
        'title': f'Alarm now · {meeting.title}',
        'body': meeting.starts_at_display + (f' · {meeting.location}' if meeting.location else '') + '. Open to snooze or dismiss.',
        'url': '/schedule',
        'tag': f'cue-alarm-{alarm.pk}',
        'minutes_before': minutes,
        'snooze_minutes': pref.snooze_minutes if pref else 5,
    })


def send_push(subscription, payload):
    private_key, _ = get_vapid_config(create=True)
    if not private_key:
        logger.warning('Web push is not configured; set both CUE_VAPID keys.')
        return False
    try:
        payload_data = json.loads(payload)
    except (TypeError, json.JSONDecodeError):
        payload_data = {}
    urgent = payload_data.get('notification_type') == 'alarm' or bool(payload_data.get('alarm_id'))
    try:
        webpush(
            subscription_info={
                'endpoint': subscription.endpoint,
                'keys': {'p256dh': subscription.p256dh, 'auth': subscription.auth},
            },
            data=payload,
            vapid_private_key=private_key,
            vapid_claims={'sub': settings.VAPID_SUBJECT},
            ttl=900 if urgent else 21600,
            headers={'Urgency': 'high' if urgent else 'normal'},
            timeout=10,
        )
    except (WebPushException, VapidException, RequestException, ValueError) as exc:
        status = getattr(getattr(exc, 'response', None), 'status_code', None)
        subscription.failure_count += 1
        if status in (404, 410):
            subscription.is_active = False
        subscription.save(update_fields=['failure_count', 'is_active', 'updated_at'])
        logger.warning('Push delivery failed for subscription id=%s status=%s', subscription.pk, status)
        return False
    subscription.failure_count = 0
    subscription.last_success_at = timezone.now()
    subscription.save(update_fields=['failure_count', 'last_success_at', 'updated_at'])
    return True


def dispatch_due_pushes(now=None):
    """Send each due alarm once to every active device registered for its user."""
    now = now or local_now()
    alarms = Alarm.objects.filter(
        meeting__status='confirmed', triggered=0, push_sent_at__isnull=True,
        remind_at__lte=_to_aware_dt(now),
    ).select_related('meeting', 'meeting__user')
    sent = 0
    for alarm in alarms:
        starts_at = alarm.meeting.starts_at_dt
        if starts_at and starts_at < now - timedelta(minutes=15):
            alarm.push_sent_at = timezone.now()
            alarm.save(update_fields=['push_sent_at'])
            continue
        subscriptions = PushSubscription.objects.filter(user=alarm.meeting.user, is_active=True)
        delivered = False
        payload = _payload(alarm)
        for subscription in subscriptions:
            delivered = send_push(subscription, payload) or delivered
        if delivered:
            alarm.push_sent_at = timezone.now()
            alarm.save(update_fields=['push_sent_at'])
            sent += 1
    return sent


def _meeting_payload(update):
    meeting = update.meeting
    alarm_set = update.kind == 'alarm_set'
    return json.dumps({
        'notification_type': update.kind,
        'meeting_id': meeting.pk,
        'event_title': meeting.title,
        'title': f'Alarm set · {meeting.title}' if alarm_set else f'Needs review · {meeting.title}',
        'body': f'Reminder ready for {meeting.starts_at_display}.' if alarm_set else f'{meeting.starts_at_display}. Review it to set an alarm.',
        'url': f'/schedule?meeting={meeting.pk}' if alarm_set else f'/inbox?meeting={meeting.pk}',
        'tag': f'cue-meeting-{meeting.pk}',
    })


def dispatch_meeting_pushes(now=None):
    """Deliver queued detection and automatic-alarm updates to web devices."""
    now = now or local_now()
    updates = MeetingNotification.objects.filter(web_sent_at__isnull=True).select_related(
        'meeting', 'meeting__user'
    ).order_by('created_at')[:100]
    sent = 0
    for update in updates:
        meeting = update.meeting
        if meeting.status == 'dismissed' or (meeting.starts_at_dt and meeting.starts_at_dt < now):
            update.web_sent_at = timezone.now()
            update.save(update_fields=['web_sent_at'])
            continue
        delivered = False
        for subscription in PushSubscription.objects.filter(user=meeting.user, is_active=True):
            delivered = send_push(subscription, _meeting_payload(update)) or delivered
        if delivered:
            update.web_sent_at = timezone.now()
            update.save(update_fields=['web_sent_at'])
            sent += 1
    return sent


def send_test_pushes(user, endpoint=None):
    """Send a real push, optionally restricted to the requesting device."""
    payload = json.dumps({
        'notification_type': 'test',
        'title': 'Test notification · Cue is ready',
        'body': 'Background reminders are enabled on this device.',
        'url': '/settings',
        'tag': 'cue-push-diagnostic',
    })
    subscriptions = PushSubscription.objects.filter(user=user, is_active=True)
    if endpoint is not None:
        subscriptions = subscriptions.filter(endpoint=endpoint)
    return sum(send_push(subscription, payload) for subscription in subscriptions)
