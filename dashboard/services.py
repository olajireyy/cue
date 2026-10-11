"""Message ingestion shared by the UI, email worker, and WhatsApp adapter."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from difflib import SequenceMatcher
import hashlib
import json
import re

from django.db import transaction
from django.utils import timezone

from cue.extractor import extract_meetings, should_scan
from cue.extractor.meeting_parser import explain_review
from cue.extractor.preferences import UserPreferences
from dashboard.models import Alarm, Meeting, MeetingEvidence, MeetingNotification, Message, UserPreference, compute_reminder_schedule, _to_aware_dt, _to_naive_dt


UPDATE_WORDS = re.compile(
    r'\b(rescheduled?|postponed?|moved?|changed?|updated?|new\s+time|instead|'
    r'delayed?|shifted?|pushed\s+back|brought\s+forward|correction|adjusted?)\b',
    re.I,
)
GENERIC_EVENT_WORDS = {
    'a', 'an', 'the', 'meeting', 'meet', 'call', 'class', 'lecture', 'session',
    'webinar', 'event', 'appointment', 'reminder', 'schedule', 'scheduled',
}

WHATSAPP_TRANSIENT_RE = re.compile(
    r'^(?:discussion\s+group\s+)?~?.+?\s+(?:is\s+typing|typing|is\s+recording\s+audio|recording\s+audio)(?:\.{0,3}|…|�)*$',
    re.I,
)
WHATSAPP_PREVIEW_RE = re.compile(
    r'^discussion\s+group\s+~?\s*(?P<author>[^:\n]{2,80})\s*(?:\n\s*)?:\s*(?P<body>[\s\S]+)$',
    re.I,
)


def strip_whatsapp_trailing_author(text, sender='', detected_author=''):
    """Remove an appended preview handle without eating the last body word."""
    match = re.search(r'[\s\n]+(~?)([A-Za-z][A-Za-z0-9_\-\.]{1,25})$', text)
    if not match:
        return text
    candidate = match.group(2).casefold()
    known = {name.casefold() for name in (sender, detected_author) if name}
    if match.group(1) == '~' or candidate in known:
        return text[:match.start()].strip()
    return text


def sanitize_whatsapp_capture(sender, body, group_name=''):
    """Remove WhatsApp chat-list chrome and reject presence/status updates."""
    clean_sender = re.sub(r'[\u202a\u202c\u200e\u200f\u202f\ufeff\xa0]+', ' ', sender or '').strip()
    clean_group = re.sub(r'[\u202a\u202c\u200e\u200f\u202f\ufeff\xa0]+', ' ', group_name or '').strip()
    clean_body = re.sub(r'[\u202a\u202c\u200e\u200f\u202f\ufeff\xa0]+', ' ', body or '').strip()

    # WhatsApp accessibility text can prepend the chat title and author to a
    # bubble. Keep those as metadata instead of storing them in the payload.
    group_prefix_removed = False
    if clean_group:
        prefix = re.match(rf'^{re.escape(clean_group)}(?P<space>\s+)(?P<rest>[\s\S]+)$', clean_body, re.I)
        if prefix and (len(prefix.group('space')) > 1 or prefix.group('rest').startswith('~')):
            clean_body = prefix.group('rest').strip()
            group_prefix_removed = True

    author_line = None if WHATSAPP_PREVIEW_RE.match(clean_body) else re.match(
        r'^(?P<author>[^:\n]{2,80})\s*\n\s*:\s*(?P<text>[\s\S]+)$', clean_body,
    )
    if author_line:
        author = author_line.group('author').strip().lstrip('~').strip()
        if author and (group_prefix_removed or clean_group or author != clean_sender):
            if not clean_group and clean_sender and clean_sender.casefold() != author.casefold():
                clean_group = clean_sender
            clean_sender = author
            clean_body = author_line.group('text').strip()
            first_token = author.split()[0]
            clean_body = re.sub(rf'\s+{re.escape(first_token)}\s*$', '', clean_body, flags=re.I).strip()

    # A chat preview may render 10:30am as two spans. Older collectors could
    # then report "We have scheduled 10" as the author and "30am ..." as the
    # body. Reassemble that clock at the ingestion boundary as a final guard.
    split_minute = re.match(r'^(?P<minute>[0-5]\d)\s*(?P<period>a\.?m\.?|p\.?m\.?)\b', clean_body, re.I)
    split_hour = re.search(r'(?P<hour>\d{1,2})\s*$', clean_sender)
    scheduling_prefix = re.search(
        r'\b(?:scheduled?|meeting|stand[\s-]?up|call|sync|interview|appointment|training)\b',
        clean_sender,
        re.I,
    )
    if clean_group and split_minute and split_hour and scheduling_prefix:
        hour = int(split_hour.group('hour'))
        if 1 <= hour <= 12:
            clean_body = f"{clean_sender}:{clean_body}"
            clean_sender = ''

    if WHATSAPP_TRANSIENT_RE.fullmatch(clean_body):
        return clean_sender, '', clean_group

    preview = WHATSAPP_PREVIEW_RE.match(clean_body)
    if preview:
        author = preview.group('author').strip().lstrip('~').strip()
        actual_body = preview.group('body').strip()
        # Preview accessibility text sometimes repeats the author's handle at
        # the end of the real message.
        first_handle = author.split()[0] if author else ''
        if first_handle:
            actual_body = re.sub(rf'\s+~\s*{re.escape(first_handle)}\s*$', '', actual_body, flags=re.I).strip()
        if not clean_group and clean_sender and clean_sender.casefold() != author.casefold():
            clean_group = clean_sender
        clean_sender = author or clean_sender
        clean_body = actual_body

    if WHATSAPP_TRANSIENT_RE.fullmatch(clean_body):
        clean_body = ''
    return clean_sender, clean_body, clean_group


def _whatsapp_content_fingerprint(value):
    value = re.sub(r'^unknown\s+subject\b', '', value or '', flags=re.I)
    value = re.sub(r'\+?\d[\d\s-]{7,}\d', ' ', value)
    return ' '.join(re.findall(r'[a-z0-9]+', value.casefold()))


def _event_title(value):
    value = re.sub(r'\s*\(from\s+.*?\)\s*$', '', value or '', flags=re.I)
    return ' '.join(re.findall(r'[a-z0-9]+', value.lower()))


def _meaningful_words(value):
    return {word for word in _event_title(value).split() if word not in GENERIC_EVENT_WORDS}


def _meeting_links(value):
    links = re.findall(r'https?://[^\s<>]+', value or '', flags=re.I)
    return {link.rstrip('.,);]').lower() for link in links}


def _title_similarity(left, right):
    left_norm, right_norm = _event_title(left), _event_title(right)
    if not left_norm or not right_norm:
        return 0.0
    return SequenceMatcher(None, left_norm, right_norm).ratio()


def _matching_decision(*, item, full_text, sender, source='', candidates, now):
    """Classify by start time only; enforce strict identity constraints for reschedules."""
    incoming_links = _meeting_links(full_text)
    incoming_words = _meaningful_words(item.title)
    explicit_update = bool(UPDATE_WORDS.search(full_text))
    ranked = []
    for candidate in candidates:
        candidate_time = candidate.starts_at_dt
        if not candidate_time or candidate.status == 'dismissed':
            continue
        delta_minutes = abs((candidate_time - item.starts_at).total_seconds()) / 60
        similarity = _title_similarity(item.title, candidate.title)
        shared_link = bool(incoming_links & _meeting_links(candidate.original_message or ''))
        candidate_words = _meaningful_words(candidate.title)
        informative = bool(incoming_words or candidate_words)
        same_sender = bool(
            sender and candidate.source_message and candidate.source_message.sender
            and sender.strip().casefold() == candidate.source_message.sender.strip().casefold()
        )
        same_source = bool(
            candidate.source and source and candidate.source.strip().casefold() == source.strip().casefold()
        )
        same_context = same_sender or (
            same_source and (candidate.source.startswith('whatsapp@') or candidate.source.startswith('email@'))
        )
        identity = 1.0 if shared_link else similarity
        ranked.append((identity, -delta_minutes, candidate, delta_minutes,
                       similarity, shared_link, informative, same_sender, same_context))

    if not ranked:
        return 'unique', None, 0.0

    ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)

    # An explicit reschedule/update may move the time substantially.
    # Rigid rules:
    # 1. Never overwrite a meeting the user manually customized in Cue.
    # 2. Never update a historical meeting that elapsed more than 4 hours ago.
    # 3. Limit reschedule horizon to within 30 days.
    # 4. Require verified identity: shared conference link, OR
    #    same sender/group with high title similarity (>= 0.80), OR
    #    same sender/group with exact title match within 7 days.
    # Unrelated senders in different chats cannot hijack another meeting.
    if explicit_update:
        for _, _, candidate, delta, similarity, shared_link, informative, same_sender, same_context in ranked:
            if candidate.is_edited:
                if shared_link or (same_context and similarity >= 0.80):
                    return 'conflict', candidate, round(similarity, 3)
                continue

            old_time = candidate.starts_at_dt
            recent_enough = old_time and old_time >= now - timedelta(hours=4)
            within_horizon = old_time and abs((old_time - item.starts_at).days) <= 30

            same_identity = shared_link or (
                same_context and (
                    (informative and similarity >= 0.80) or
                    (_event_title(item.title) == _event_title(candidate.title) and abs((old_time - item.starts_at).days) <= 7)
                )
            )
            if recent_enough and within_horizon and same_identity and delta > 1:
                return 'updated', candidate, round(1.0 if shared_link else max(0.80, similarity), 3)

    for _, _, candidate, delta, similarity, shared_link, informative, _, _ in ranked:
        if delta <= 5 and (shared_link or (informative and similarity >= 0.82)):
            return 'merged', candidate, round(1.0 if shared_link else similarity, 3)

    for _, _, candidate, delta, similarity, _, informative, _, _ in ranked:
        same_generic_title = not informative and _event_title(item.title) == _event_title(candidate.title)
        if delta <= 15 and (similarity >= 0.45 or same_generic_title):
            return 'possible_duplicate', candidate, round(max(0.5, similarity), 3)

    for _, _, candidate, delta, similarity, _, _, _, _ in ranked:
        if delta <= 1:
            return 'conflict', candidate, round(max(0.0, 1.0 - similarity), 3)

    return 'unique', None, 0.0


def _record_evidence(meeting, message, item, decision, confidence):
    MeetingEvidence.objects.get_or_create(
        meeting=meeting, message=message,
        defaults=dict(
            decision=decision, extracted_title=item.title,
            extracted_starts_at=_to_aware_dt(item.starts_at),
            extracted_location=item.location or '', confidence=confidence,
        ),
    )


def local_now():
    return timezone.make_naive(timezone.now(), timezone.get_default_timezone())


def preferences_for(user):
    if user is None or not user.pk:
        raise ValueError('A saved user is required for ingestion.')
    pref, _ = UserPreference.objects.get_or_create(user=user)
    return pref


@dataclass
class IngestionResult:
    message: Message | None
    meetings: list
    duplicate: bool = False


def ingestion_key(user_id, source, external_id):
    if not external_id:
        return None
    identity = json.dumps([user_id, source, str(external_id)], ensure_ascii=False)
    return hashlib.sha256(identity.encode('utf-8')).hexdigest()


@transaction.atomic
def schedule_reminder(meeting, lead_minutes, *, replace=False, now=None):
    """Persist the tier cadence, advance alert and event-time alarm, without replaying history."""
    Meeting.objects.select_for_update().get(pk=meeting.pk)
    now = _to_naive_dt(now) if now is not None else local_now()
    if replace:
        # Retain action history and a user's current snooze/ringing alarm.
        meeting.alarms.filter(triggered=False, snoozed_at__isnull=True,
                             remind_at__gt=_to_aware_dt(now)).delete()
    elif meeting.alarms.exists():
        return meeting.alarms.order_by('remind_at', 'id').first()
    if meeting.status != 'confirmed' or not meeting.starts_at_dt or meeting.starts_at_dt <= now:
        return None
    lead = meeting.reminder_lead_minutes
    if lead is None:
        lead = lead_minutes
    lead = min(30, max(0, int(lead)))
    times = set(compute_reminder_schedule(meeting.starts_at_dt, meeting.reminder_tier,
                meeting.custom_advance_interval, meeting.custom_same_day_interval, now=now))
    final = meeting.starts_at_dt - timedelta(minutes=lead)
    final = final if final > now else meeting.starts_at_dt
    times.add(final)
    times.add(meeting.starts_at_dt)
    for at in sorted(times):
        meeting.alarms.get_or_create(remind_at=_to_aware_dt(at),
                                    defaults={'created_at': _to_aware_dt(now), 'kind': 'alarm' if at == meeting.starts_at_dt else 'heads_up' if at == final else 'reminder'})
    return meeting.alarms.filter(triggered=False).order_by('remind_at', 'id').first()


def queue_meeting_notification(meeting):
    """Queue one user-facing update for a newly detected event."""
    kind = 'alarm_set' if meeting.status == 'confirmed' else 'detected'
    return MeetingNotification.objects.get_or_create(meeting=meeting, defaults={'kind': kind})[0]


@transaction.atomic
def ingest_message(*, user, source, body, sender='', subject='', received_at=None,
                   external_id=None, group_name='', now=None,
                   capture_status='full', capture_source=None, is_edit=False):
    if not isinstance(body, str) or not isinstance(subject, str):
        raise ValueError('Message text and subject must be strings.')
    now = now or local_now()
    received = _to_naive_dt(received_at) if received_at is not None else now
    if received is None:
        raise ValueError('Invalid message timestamp.')
    if source.lower().startswith('whatsapp'):
        sender, body, group_name = sanitize_whatsapp_capture(sender, body, group_name)
        if not body:
            return IngestionResult(None, [])
        source = f'whatsapp@{group_name}' if group_name else 'whatsapp'
        capture_source = capture_source or 'bubble'
    else:
        capture_source = capture_source or 'message'
    from dashboard.contacts import resolve_sender_alias
    sender = resolve_sender_alias(user, sender)
    pref = preferences_for(user)
    prefs = UserPreferences(pref.get_trigger_list(), pref.get_ignore_list(),
                            pref.auto_alarm, pref.reminder_minutes_before)
    key = ingestion_key(user.pk, source, external_id)
    preview_to_update = None
    edit_to_update = None
    if key:
        existing = Message.objects.filter(ingestion_key=key).first()
        if existing:
            incoming_fingerprint = _whatsapp_content_fingerprint(body)
            existing_fingerprint = _whatsapp_content_fingerprint(existing.body)
            if is_edit or (source.lower().startswith('whatsapp') and existing_fingerprint and incoming_fingerprint != existing_fingerprint and not incoming_fingerprint.startswith(existing_fingerprint)):
                edit_to_update = existing
            elif source.lower().startswith('whatsapp') and capture_status == 'full' \
                    and existing.capture_status != 'full' \
                    and incoming_fingerprint.startswith(existing_fingerprint):
                preview_to_update = existing
            else:
                return IngestionResult(existing, list(existing.extracted_meetings.all()), True)
    if source.lower().startswith('whatsapp') and key and preview_to_update is None and edit_to_update is None:
        # Older collectors saved the short sidebar preview before opening the
        # chat. When its complete bubble arrives, repair that saved message
        # and its event instead of creating a second event with a partial body.
        incoming_fingerprint = _whatsapp_content_fingerprint(body)
        for preview in Message.objects.filter(
            user=user, source=source, sender__iexact=sender,
            capture_status__in=('preview', 'unverified'),
        ).order_by('-id')[:20]:
            previous = _whatsapp_content_fingerprint(preview.body)
            seen_at = preview.received_at_dt
            if not (
                20 <= len(preview.body) <= len(body)
                and (len(incoming_fingerprint) == len(previous)
                     or len(incoming_fingerprint) >= len(previous) + 5)
                and incoming_fingerprint.startswith(previous)
                and seen_at and abs((seen_at - received).total_seconds()) <= 600
            ):
                continue
            preview_to_update = preview
            break
    elif source.lower().startswith('whatsapp') and preview_to_update is None and edit_to_update is None:
        # WhatsApp occasionally re-renders the same preview without a stable
        # DOM id. Suppress an exact replay from the same chat while preserving
        # the same announcement received from another person or group.
        cutoff = received - timedelta(hours=12)
        incoming_fingerprint = _whatsapp_content_fingerprint(body)
        for existing in Message.objects.filter(
            user=user, source=source, sender__iexact=sender,
        ).order_by('-id')[:20]:
            seen_at = existing.received_at_dt
            same_content = _whatsapp_content_fingerprint(existing.body) == incoming_fingerprint
            if same_content and seen_at and cutoff <= seen_at <= received + timedelta(minutes=1):
                return IngestionResult(existing, list(existing.extracted_meetings.all()), True)
    full_text = '\n'.join(part for part in [subject, body] if part)
    extracted = extract_meetings(full_text, prefs, source=source, sender=sender,
                                 group_name=group_name, reference_time=received)
    if not extracted and not should_scan(full_text, prefs) and preview_to_update is None and edit_to_update is None:
        return IngestionResult(None, [])
    values = dict(user=user, source=source, sender=sender, subject=subject, body=body,
                  received_at=_to_aware_dt(received), created_at=_to_aware_dt(now), processed=True,
                  capture_status=capture_status, capture_source=capture_source,
                  review_details=explain_review(full_text, prefs, reference_time=received) if not extracted else {})
    if edit_to_update is not None:
        message = edit_to_update
        message.body = body
        message.capture_status = 'full'
        message.capture_source = capture_source
        message.capture_checked_at = timezone.now()
        message.review_details = explain_review(full_text, prefs, reference_time=received) if not extracted else {}
        message.save(update_fields=['body', 'capture_status', 'capture_source', 'capture_checked_at', 'review_details'])

        existing_meetings = list(message.extracted_meetings.select_for_update().all())
        updated_meetings = []
        if existing_meetings:
            if extracted:
                for idx, item in enumerate(extracted):
                    if idx < len(existing_meetings):
                        meeting = existing_meetings[idx]
                        if not meeting.original_title:
                            meeting.original_title = meeting.title
                            meeting.original_starts_at = meeting.starts_at
                            meeting.original_location = meeting.location or ''
                        if not meeting.is_edited and _meaningful_words(item.title):
                            meeting.title = item.title
                        if not meeting.is_edited:
                            meeting.starts_at = _to_aware_dt(item.starts_at)
                            if item.ends_at:
                                meeting.ends_at = _to_aware_dt(item.ends_at)
                        if item.location:
                            meeting.location = item.location
                        meeting.original_message = full_text
                        meeting.match_status = 'updated'
                        meeting.save()
                        _record_evidence(meeting, message, item, 'updated', 1.0)
                        if meeting.status == 'confirmed':
                            schedule_reminder(meeting, pref.reminder_minutes_before, replace=True, now=now)
                        queue_meeting_notification(meeting)
                        updated_meetings.append(meeting)
                    else:
                        new_meeting = Meeting.objects.create(
                            user=user, title=item.title, starts_at=_to_aware_dt(item.starts_at),
                            ends_at=_to_aware_dt(item.ends_at),
                            location=item.location, source=item.source, original_message=full_text,
                            status='confirmed' if pref.auto_alarm and item.starts_at > now else 'pending',
                            source_message=message, created_at=_to_aware_dt(now),
                            reminder_tier=pref.default_reminder_tier,
                            custom_advance_interval=pref.default_custom_advance,
                            custom_same_day_interval=pref.default_custom_same_day,
                            match_status='unique', match_confidence=1.0,
                        )
                        _record_evidence(new_meeting, message, item, 'created', 1.0)
                        schedule_reminder(new_meeting, pref.reminder_minutes_before, now=now)
                        queue_meeting_notification(new_meeting)
                        updated_meetings.append(new_meeting)
            else:
                for meeting in existing_meetings:
                    meeting.original_message = full_text
                    meeting.match_status = 'conflict'
                    meeting.save(update_fields=['original_message', 'match_status'])
                    MeetingNotification.objects.get_or_create(
                        meeting=meeting, defaults={'kind': 'needs_review'}
                    )
                    updated_meetings.append(meeting)
            return IngestionResult(message, updated_meetings)
        elif extracted:
            for item in extracted:
                meeting = Meeting.objects.create(
                    user=user, title=item.title, starts_at=_to_aware_dt(item.starts_at),
                    ends_at=_to_aware_dt(item.ends_at),
                    location=item.location, source=item.source, original_message=full_text,
                    status='confirmed' if pref.auto_alarm and item.starts_at > now else 'pending',
                    source_message=message, created_at=_to_aware_dt(now),
                    reminder_tier=pref.default_reminder_tier,
                    custom_advance_interval=pref.default_custom_advance,
                    custom_same_day_interval=pref.default_custom_same_day,
                    match_status='unique', match_confidence=1.0,
                )
                _record_evidence(meeting, message, item, 'created', 1.0)
                schedule_reminder(meeting, pref.reminder_minutes_before, now=now)
                queue_meeting_notification(meeting)
                updated_meetings.append(meeting)
            return IngestionResult(message, updated_meetings)
        return IngestionResult(message, [])
    if preview_to_update is not None:
        message = preview_to_update
        message.body = body
        message.capture_status = 'full'
        message.capture_source = capture_source
        message.capture_checked_at = timezone.now()
        message.review_details = explain_review(full_text, prefs, reference_time=received) if not extracted else {}
        fields = ['body', 'capture_status', 'capture_source', 'capture_checked_at', 'review_details']
        if key and message.ingestion_key != key:
            message.ingestion_key = key
            fields.append('ingestion_key')
        message.save(update_fields=fields)
        linked = {item.id: item for item in message.extracted_meetings.all()}
        for evidence in message.meeting_evidence.select_related('meeting'):
            linked[evidence.meeting_id] = evidence.meeting
        if linked:
            for meeting in linked.values():
                if meeting.source_message_id == message.id:
                    meeting.original_message = full_text
                    meeting.save(update_fields=['original_message'])
            return IngestionResult(message, list(linked.values()))
        if not extracted and not should_scan(full_text, prefs):
            return IngestionResult(message, [])
    elif key:
        message, created = Message.objects.get_or_create(ingestion_key=key, defaults=values)
        if not created:
            return IngestionResult(message, list(message.extracted_meetings.all()), True)
    else:
        message = Message.objects.create(**values)
    meetings = []
    for item in extracted:
        candidates = list(
            Meeting.objects.select_for_update().filter(
                user=user, status__in=['pending', 'confirmed'],
            ).exclude(source_message=message).order_by('-id')[:200]
        )
        decision, related, confidence = _matching_decision(
            item=item, full_text=full_text, sender=sender, source=source,
            candidates=candidates, now=now,
        )

        if decision == 'merged' and related:
            _record_evidence(related, message, item, decision, confidence)
            related.source_count = max(1, related.source_count) + 1
            if related.match_status == 'unique':
                related.match_status = 'merged'
            related.match_confidence = max(related.match_confidence, confidence)
            related.save(update_fields=['source_count', 'match_status', 'match_confidence'])
            meetings.append(related)
            continue

        if decision == 'updated' and related:
            _record_evidence(related, message, item, decision, confidence)
            if not related.original_title:
                related.original_title = related.title
                related.original_starts_at = related.starts_at
                related.original_location = related.location or ''
            if not related.is_edited and _meaningful_words(item.title):
                related.title = item.title
            if not related.is_edited:
                related.starts_at = _to_aware_dt(item.starts_at)
                if item.ends_at:
                    related.ends_at = _to_aware_dt(item.ends_at)
            if item.location:
                related.location = item.location
            related.original_message = full_text
            related.source_count = max(1, related.source_count) + 1
            related.match_status = 'updated'
            related.match_confidence = confidence
            related.save()
            if related.status == 'confirmed':
                schedule_reminder(related, pref.reminder_minutes_before, replace=True, now=now)
            queue_meeting_notification(related)
            meetings.append(related)
            continue

        # Historical events remain reviewable but cannot auto-confirm/fire now.
        needs_match_review = decision in ('possible_duplicate', 'conflict')
        status = 'confirmed' if pref.auto_alarm and item.starts_at > now and not needs_match_review else 'pending'
        meeting = Meeting.objects.create(
            user=user, title=item.title, starts_at=_to_aware_dt(item.starts_at),
            ends_at=_to_aware_dt(item.ends_at),
            location=item.location, source=item.source, original_message=full_text,
            status=status, source_message=message, created_at=_to_aware_dt(now),
            reminder_tier=pref.default_reminder_tier,
            custom_advance_interval=pref.default_custom_advance,
            custom_same_day_interval=pref.default_custom_same_day,
            match_status=decision, match_confidence=confidence,
            related_meeting=related,
        )
        _record_evidence(meeting, message, item, 'created' if decision == 'unique' else decision, confidence)
        if decision == 'conflict' and related:
            related.match_status = 'conflict'
            related.related_meeting = meeting
            related.save(update_fields=['match_status', 'related_meeting'])
        schedule_reminder(meeting, pref.reminder_minutes_before, now=now)
        queue_meeting_notification(meeting)
        meetings.append(meeting)
    if not meetings and not message.review_dismissed_at:
        MeetingNotification.objects.get_or_create(message=message, defaults={'kind': 'needs_review'})
    return IngestionResult(message, meetings)


def ingest_whatsapp_message(user_id, sender, text, group_name='', sent_at=None, external_id=None, is_edit=False):
    """Keep browser automation outside ORM code and refresh preferences per message."""
    from django.contrib.auth import get_user_model
    from django.db import close_old_connections
    close_old_connections()
    try:
        user = get_user_model().objects.get(pk=user_id, is_active=True)
        return ingest_message(user=user, source='whatsapp', body=text, sender=sender,
                              group_name=group_name, received_at=sent_at,
                              external_id=external_id, is_edit=is_edit)
    finally:
        close_old_connections()


def mark_whatsapp_capture_checked(user_id, message_id):
    """Record a failed full-bubble lookup without touching the saved text."""
    from django.db import close_old_connections
    close_old_connections()
    try:
        Message.objects.filter(
            id=message_id, user_id=user_id, source__startswith='whatsapp',
            capture_status__in=('preview', 'unverified'),
        ).update(capture_checked_at=timezone.now())
    finally:
        close_old_connections()
