"""Discovery prompts and optional repeats, separate from alarm retries."""
from html import unescape

from django.utils.html import strip_tags


def _short(value, limit):
    clean = ' '.join(unescape(strip_tags(str(value or ''))).split())
    if len(clean) <= limit:
        return clean
    return clean[:limit - 1].rstrip() + '…'


def review_notice(message):
    """A useful, bounded glimpse of the same evidence shown in Review."""
    sender = _short(message.sender or 'Unknown sender', 55)
    group = _short(message.group_name, 45)
    title = _short(f'Review · {sender}' + (f' in {group}' if group else ''), 75)
    details = message.review_details or {}
    reason = _short(details.get('reason') or 'This may be about an event.', 125)
    blocker = str(details.get('blocker') or '').lower()
    if 'no time of day' in blocker:
        missing = 'Time needed.'
    elif 'no date' in blocker and 'no clear date or time' not in blocker:
        missing = 'Date needed.'
    elif 'no clear date or time' in blocker:
        missing = 'Date and time needed.'
    elif 'could not be sure' in blocker:
        missing = 'Check the event wording.'
    else:
        missing = 'Check the details.'
    excerpt = _short(' '.join(part for part in (message.subject, message.body) if part), 85)
    body = f'{reason} {missing}' + (f' · “{excerpt}”' if excerpt else '')
    return title, _short(body, 280)


def owner(update):
    return update.meeting.user if update.meeting_id else update.message.user

def actionable(update, now):
    if update.message_id:
        message = update.message
        return not message.review_dismissed_at and not message.extracted_meetings.exists() and not message.meeting_evidence.exists()
    meeting = update.meeting
    if meeting.starts_at_dt and meeting.starts_at_dt <= now: return False
    if update.kind == 'alarm_set':
        return meeting.status == 'confirmed' and meeting.alarms.filter(triggered=False).exists()
    return meeting.status == 'pending'

def meeting_excerpt(meeting, limit=85):
    """A bounded quote from the meeting's source message or original text."""
    if not meeting:
        return ''
    source = getattr(meeting, 'source_message', None)
    raw = (source.body if source and source.body else getattr(meeting, 'original_message', '')) or ''
    return _short(raw, limit)


def content(update):
    if update.message_id:
        title, body = review_notice(update.message)
        return title, body, f'/inbox?tab=review&message={update.message_id}'
    meeting = update.meeting
    excerpt = meeting_excerpt(meeting, 85)
    quote = f' · “{excerpt}”' if excerpt else ''
    if update.kind == 'alarm_set':
        body = f'{meeting.source_caption + " · " if meeting.source_caption else ""}{meeting.starts_at_display}.{quote}'
        return (f'Alarm set · {meeting.display_title}', _short(body, 280), f'/schedule?meeting={meeting.pk}')
    body = f'{meeting.source_caption + " · " if meeting.source_caption else ""}{meeting.starts_at_display}. Approve to set an alarm.{quote}'
    return (f'Detected · {meeting.display_title}', _short(body, 280), f'/inbox?meeting={meeting.pk}')


REPEAT_CHOICES = ('off', 'auto', '30m', '1h', '6h', '12h', '1d', '7d')

def repeat_interval(update, preference, now):
    from datetime import timedelta
    if preference == 'off' or update.kind not in ('detected', 'needs_review') or not actionable(update, now):
        return None
    fixed = {'30m': 30, '1h': 60, '6h': 360, '12h': 720, '1d': 1440, '7d': 10080}
    if preference in fixed:
        return timedelta(minutes=fixed[preference])
    if preference != 'auto':
        return None
    if not update.meeting_id or not update.meeting.starts_at_dt:
        return timedelta(days=1)
    remaining = update.meeting.starts_at_dt - now
    for threshold, minutes in [(7*1440,10080),(2*1440,1440),(1440,720),(360,360),(60,60)]:
        if remaining > timedelta(minutes=threshold):
            return timedelta(minutes=minutes)
    return timedelta(minutes=30)


def prepare_repeats(now):
    """Start at most one new round per cron pass, under a shared row lock."""
    from django.db import transaction
    from django.db.models import Q
    from dashboard.models import MeetingNotification, UserPreference, _to_naive_dt, _to_aware_dt
    enabled = dict(UserPreference.objects.exclude(notice_repeat='off').values_list('user_id', 'notice_repeat'))
    if not enabled:
        return
    ids = MeetingNotification.objects.filter(kind__in=['detected','needs_review']).filter(
        Q(meeting__user_id__in=enabled, meeting__status='pending') |
        Q(message__user_id__in=enabled, message__review_dismissed_at__isnull=True)
    ).values_list('pk', flat=True)
    for pk in ids.iterator():
        with transaction.atomic():
            update = MeetingNotification.objects.select_for_update(of=('self',)).select_related('meeting','message').filter(pk=pk).first()
            if update is None:
                continue
            interval = repeat_interval(update, enabled.get(update.meeting.user_id if update.meeting_id else update.message.user_id, 'auto'), now)
            sent = [t for t in (update.repeat_started_at, update.native_sent_at, update.web_sent_at) if t is not None]
            last = update.repeat_started_at or (min(sent) if sent else None)
            if interval is None or last is None or now - _to_naive_dt(last) < interval:
                continue
            update.repeat_sequence += 1
            update.repeat_started_at = _to_aware_dt(now)
            update.native_sent_at = update.web_sent_at = None
            update.native_delivered = []; update.web_delivered = []
            update.save(update_fields=['repeat_sequence','repeat_started_at','native_sent_at','web_sent_at','native_delivered','web_delivered'])


def delivery_allowed(update, now):
    if not actionable(update, now):
        return False
    if update.repeat_sequence:
        from dashboard.models import UserPreference
        return not UserPreference.objects.filter(user=owner(update), notice_repeat='off').exists()
    return True
