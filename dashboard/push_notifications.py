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

from dashboard.alarm_options import effective_options, event_countdown
from dashboard.discovery_notifications import actionable, owner, content, prepare_repeats, delivery_allowed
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
    from dashboard.discovery_notifications import meeting_excerpt, _short
    excerpt = meeting_excerpt(meeting, 85)
    quote = f' · “{excerpt}”' if excerpt else ''
    body = (meeting.source_caption + ' · ' if meeting.source_caption else '') + meeting.starts_at_display + (f' · {meeting.location}' if meeting.location else '') + quote
    return json.dumps({
        'alarm_id': alarm.pk,
        'notification_type': alarm.kind,
        'title': f"{event_countdown(meeting.starts_at) if alarm.kind != 'alarm' else 'Alarm now'} · {meeting.display_title}",
        'body': _short(body, 280),
        'url': f'/schedule?meeting={meeting.pk}',
        'tag': f'cue-alarm-{alarm.pk}',
        'minutes_before': minutes,
        'snooze_minutes': effective_options(meeting, pref)['snooze_minutes'],
        'silent': not effective_options(meeting,pref)['sound_enabled'] or (alarm.kind=='reminder' and effective_options(meeting,pref)['notification_duration_seconds']==0),
        'vibration_enabled': effective_options(meeting,pref)['vibration_enabled'],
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
    urgent = payload_data.get('notification_type') == 'alarm'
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
        if alarm.remind_at_dt < now - timedelta(minutes=15):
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
    title, body, url = content(update)
    options=effective_options(update.meeting if update.meeting_id else None, UserPreference.objects.filter(user=owner(update)).first())
    return json.dumps({'silent':not options['sound_enabled'] or options['notification_duration_seconds']==0,'vibration_enabled':options['vibration_enabled'],'title': title, 'body': body, 'notification_type': update.kind,
                       'meeting_id': update.meeting_id, 'message_id': update.message_id, 'notification_id': update.pk,
                       'repeat_sequence': update.repeat_sequence, 'url': url, 'tag': f'cue-update-{update.pk}'})


def dispatch_meeting_pushes(now=None, notification_ids=None, *, prepare=True):
    """Deliver each round once per browser subscription; failed recipients can retry."""
    from django.db import transaction
    now = now or local_now()
    if notification_ids is None and prepare:
        prepare_repeats(now)
    pending = MeetingNotification.objects.filter(web_sent_at__isnull=True)
    if notification_ids is not None:
        pending = pending.filter(pk__in=notification_ids)
    from dashboard.discovery_notifications import with_recipients
    pending = with_recipients(pending, PushSubscription)
    ids = list(pending.order_by('created_at').values_list('pk', flat=True)[:100])
    sent = 0
    for pk in ids:
        with transaction.atomic():
            update = MeetingNotification.objects.select_for_update(of=('self',)).select_related('meeting','message').filter(pk=pk).first()
            if update is None or update.web_sent_at: continue
            if not delivery_allowed(update, now):
                update.web_sent_at = timezone.now(); update.save(update_fields=['web_sent_at']); continue
            subscriptions = list(PushSubscription.objects.filter(user=owner(update), is_active=True))
            delivered = set(update.web_delivered)
            for subscription in subscriptions:
                if subscription.pk in delivered: continue
                if send_push(subscription, _meeting_payload(update)):
                    delivered.add(subscription.pk)
                    update.web_delivered = sorted(delivered)
                    update.repeat_started_at = update.repeat_started_at or _to_aware_dt(now)
                    update.save(update_fields=['web_delivered','repeat_started_at'])
                    sent += 1
            if subscriptions and all(s.pk in delivered for s in subscriptions):
                update.web_sent_at = timezone.now(); update.save(update_fields=['web_sent_at'])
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
