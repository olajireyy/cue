import re

from django.db import migrations


TRANSIENT_RE = re.compile(
    r'^(?:discussion\s+group\s+)?~?.+?\s+(?:is\s+typing|typing|is\s+recording\s+audio|recording\s+audio)(?:\.{0,3}|…|�)*$',
    re.I,
)
PREVIEW_RE = re.compile(
    r'^discussion\s+group\s+~?\s*(?P<author>[^:\n]{2,80})\s*(?:\n\s*)?:\s*(?P<body>[\s\S]+)$',
    re.I,
)
EVENT_RE = re.compile(
    r'\b(meeting|stand[ -]?up|interview|lecture|class|webinar|presentation|catch[ -]?up|reminder|deadline|consultation|training|appointment|defen[cs]e|exam|test|quiz|workshop|event|1\s*[: -]\s*1)\b',
    re.I,
)
CASUAL_CALL_RE = re.compile(
    r'\b(?:call|message|text|chat)\s+(?:me|him|her|them|us)\s+(?:on|via)\s+(?:whatsapp|phone|telegram)\b',
    re.I,
)
CHAT_AD_RE = re.compile(
    r'(?:project developer available|what i offer:|affordable rates|deposit to start|dm me your|balance on delivery)',
    re.I,
)
KNOWN_NOISE_PHRASES = (
    ('thanks for your order', 'billing address'),
    ('order is processing', 'shipping address'),
    ('actively looking for specialists', 'set up your profile'),
    ('cronjob failed', 'last execution attempt'),
)


def canonical_body(value):
    value = re.sub(r'^unknown\s+subject\b', '', value or '', flags=re.I)
    if re.search(r'\n\s*:\s*\n', value):
        value = re.split(r'\n\s*:\s*\n', value, maxsplit=1)[1]
    value = re.sub(r'\+?\d[\d\s-]{7,}\d', ' ', value)
    return ' '.join(re.findall(r'[a-z0-9]+', value.casefold()))


def clean_existing_whatsapp_messages(apps, schema_editor):
    Message = apps.get_model('dashboard', 'Message')
    Meeting = apps.get_model('dashboard', 'Meeting')
    seen = {}

    for message in Message.objects.filter(source__istartswith='whatsapp').order_by('id').iterator():
        sender = re.sub(r'[\u202a\u202c\u200e\u200f\u202f\ufeff\xa0]+', ' ', message.sender or '').strip()
        body = re.sub(r'[\u202a\u202c\u200e\u200f\u202f\ufeff\xa0]+', ' ', message.body or '').strip()
        group = message.source.split('@', 1)[1].strip() if '@' in message.source else ''
        preview = PREVIEW_RE.match(body)
        if preview:
            author = preview.group('author').strip().lstrip('~').strip()
            actual = preview.group('body').strip()
            first_handle = author.split()[0] if author else ''
            if first_handle:
                actual = re.sub(rf'\s+~\s*{re.escape(first_handle)}\s*$', '', actual, flags=re.I).strip()
            group = group or sender
            sender = author or sender
            body = actual

        has_event = Meeting.objects.filter(source_message_id=message.pk).exists()
        transient = not body or bool(TRANSIENT_RE.fullmatch(body))
        relevant = (
            bool(EVENT_RE.search(body))
            and not bool(CASUAL_CALL_RE.search(body))
            and len(CHAT_AD_RE.findall(body)) < 2
        )
        if not has_event and (transient or not relevant):
            message.delete()
            continue

        source = (f'whatsapp@{group}' if group else 'whatsapp')[:100]
        duplicate_key = (
            message.user_id, source.casefold(), sender.casefold(),
            canonical_body(body), str(message.received_at or '')[:10],
        )
        if duplicate_key in seen:
            keeper = seen[duplicate_key]
            keeper_meetings = list(Meeting.objects.filter(source_message_id=keeper.pk))
            for duplicate_meeting in Meeting.objects.filter(source_message_id=message.pk):
                duplicate_title = re.sub(r'\s*\(from\s+.*?\)\s*$', '', duplicate_meeting.title or '', flags=re.I).casefold()
                same_event = next((candidate for candidate in keeper_meetings if
                    candidate.starts_at == duplicate_meeting.starts_at and
                    re.sub(r'\s*\(from\s+.*?\)\s*$', '', candidate.title or '', flags=re.I).casefold() == duplicate_title
                ), None)
                if same_event:
                    duplicate_meeting.delete()
            message.delete()
            continue
        seen[duplicate_key] = message
        Message.objects.filter(pk=message.pk).update(source=source, sender=sender, body=body)

    # Older non-WhatsApp captures may also have entered review because a
    # footer contained a broad keyword such as "review" or "consultation".
    for message in Message.objects.order_by('id').iterator():
        if Meeting.objects.filter(source_message_id=message.pk).exists():
            continue
        body_lower = (message.body or '').casefold()
        known_noise = any(all(phrase in body_lower for phrase in pair) for pair in KNOWN_NOISE_PHRASES)
        has_event_intent = bool(EVENT_RE.search(message.body or '')) or bool(re.search(
            r'https?://(?:meet\.google|[^\s]*zoom|teams\.microsoft|[^\s]*webex)',
            message.body or '', re.I,
        ))
        if known_noise or not has_event_intent:
            message.delete()

    # A date-only attendance question used to be assigned an arbitrary time
    # and then shown as an ended meeting. Keep the message for review and
    # remove only the untouched automatic event.
    clock_re = re.compile(r'\b(?:[01]?\d|2[0-3])(?::[0-5]\d)?\s*(?:am|pm)\b|\b(?:[01]?\d|2[0-3]):[0-5]\d\b', re.I)
    for meeting in Meeting.objects.exclude(source_message_id=None).iterator():
        message = Message.objects.filter(pk=meeting.source_message_id).first()
        if not message:
            continue
        body = message.body or ''
        attendance_question = bool(re.search(r'\b(?:hope|will|can)\b[^?]{0,100}\battend\b[^?]{0,100}\?', body, re.I))
        if attendance_question and not clock_re.search(body) and not meeting.is_edited and not meeting.review_outcome:
            meeting.delete()


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0007_safe_event_matching')]

    operations = [migrations.RunPython(clean_existing_whatsapp_messages, migrations.RunPython.noop)]
