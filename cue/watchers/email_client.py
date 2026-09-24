"""Read-only IMAP capture using UID cursors; failures are retried by the caller."""
from dataclasses import dataclass
from datetime import datetime
import email
import email.utils
import imaplib
import re

from cue.watchers.email_watcher import RawEmail, _decode_header_value, _extract_body


@dataclass
class EmailBatch:
    uid_validity: str
    last_uid: int
    messages: list[RawEmail]


def fetch_email_batch(*, host, email_address, password, port=993, uid_validity='',
                      last_uid=0, since_datetime, limit=100):
    """Read oldest outstanding UIDs first, whether read or unread. Never mark seen."""
    mail = imaplib.IMAP4_SSL(host, port, timeout=30)
    try:
        mail.login(email_address, password)
        status, _ = mail.select('INBOX', readonly=True)
        if status != 'OK':
            raise RuntimeError('Could not select INBOX.')
        _, values = mail.response('UIDVALIDITY')
        if not values or not values[0]:
            raise RuntimeError('The server did not provide UIDVALIDITY.')
        validity = values[0].decode('ascii')
        cursor = last_uid if validity == uid_validity else 0
        # SINCE is a server arrival-date filter, not a message Date-header filter.
        cutoff = since_datetime.strftime('%d-%b-%Y')
        status, data = mail.uid('search', None, f'(UID {cursor + 1}:* SINCE "{cutoff}")')
        if status != 'OK':
            raise RuntimeError('Email search failed.')
        uids = sorted({int(uid) for uid in (data[0] or b'').split() if int(uid) > cursor})[:limit]
        messages = []
        for uid in uids:
            status, parts = mail.uid('fetch', str(uid), '(UID INTERNALDATE BODY.PEEK[])')
            if status != 'OK':
                raise RuntimeError('Email fetch failed; scan will retry.')
            payloads = [part for part in parts or [] if isinstance(part, tuple)]
            if not payloads:
                # An expunged message has no payload and can be skipped safely.
                cursor = uid
                continue
            metadata, payload = payloads[0]
            internal = re.search(rb'INTERNALDATE "([^"]+)"', metadata)
            if not internal:
                raise RuntimeError('Email arrival time is missing; scan will retry.')
            arrived = datetime.strptime(internal.group(1).decode('ascii'), '%d-%b-%Y %H:%M:%S %z')
            cutoff_aware = since_datetime if since_datetime.tzinfo else since_datetime.astimezone()
            if arrived >= cutoff_aware:
                parsed = email.message_from_bytes(payload)
                try:
                    sent = email.utils.parsedate_to_datetime(parsed.get('Date', ''))
                    if sent.tzinfo is None:
                        sent = sent.replace(tzinfo=arrived.tzinfo)
                except (TypeError, ValueError, AttributeError):
                    sent = arrived
                messages.append(RawEmail(
                    sender=_decode_header_value(parsed.get('From', '')),
                    subject=_decode_header_value(parsed.get('Subject', '')),
                    body=_extract_body(parsed), received_at=sent,
                    message_id=(parsed.get('Message-ID', '').strip() or f'{validity}:{uid}'),
                ))
            cursor = uid
        return EmailBatch(validity, cursor, messages)
    finally:
        try:
            mail.logout()
        except (OSError, imaplib.IMAP4.error):
            pass
