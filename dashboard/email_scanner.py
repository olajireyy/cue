"""Durable email scans shared by Scan Now and the worker."""
import logging

from django.db import close_old_connections, transaction
from cue.watchers.email_client import fetch_email_batch
from dashboard.models import EmailAccount, GmailScanReceipt, Message, _to_aware_dt, _to_naive_dt
from dashboard.services import ingest_message, ingestion_key, local_now

logger = logging.getLogger(__name__)


def scan_account(account):
    if not account.is_active or not account.user_id or not account.user.is_active:
        return 0
    if account.auth_type == 'google':
        from dashboard.gmail_oauth import fetch_gmail_messages, scan_rules_hash
        rules_hash = scan_rules_hash(account.user_id)
        messages = fetch_gmail_messages(account, rules_hash=rules_hash)
        next_validity, next_uid = account.imap_uid_validity, account.imap_last_uid
    else:
        batch = fetch_email_batch(host=account.host, email_address=account.email,
            password=account.decrypted_password, port=account.port, since_datetime=account.created_at,
            uid_validity=account.imap_uid_validity, last_uid=account.imap_last_uid)
        messages = batch.messages
        next_validity, next_uid = batch.uid_validity, batch.last_uid
    count = 0
    for raw in messages:
        # Adopt exact pre-cursor records so upgrading does not replay history.
        key = ingestion_key(account.user_id, f'email:{account.pk}', raw.message_id)
        if not Message.objects.filter(ingestion_key=key).exists():
            legacy = Message.objects.filter(user_id=account.user_id,
                source=f'email:{account.name}', sender=raw.sender,
                ingestion_key__isnull=True)
            for saved in legacy:
                if (saved.subject or '') == (raw.subject or '') and (saved.body or '') == (raw.body or '') and _to_naive_dt(saved.received_at) == _to_naive_dt(raw.received_at):
                    Message.objects.filter(pk=saved.pk, ingestion_key__isnull=True).update(ingestion_key=key)
                    break
        with transaction.atomic():
            result = ingest_message(user=account.user, source=f'email:{account.pk}',
                sender=raw.sender, subject=raw.subject, body=raw.body,
                received_at=raw.received_at, external_id=raw.message_id)
            provider_id = getattr(raw, 'provider_id', '')
            if provider_id:
                if result.message and result.message.provider_id != provider_id:
                    Message.objects.filter(pk=result.message.pk).update(provider_id=provider_id)
                if account.auth_type == 'google':
                    GmailScanReceipt.objects.update_or_create(account=account, provider_id=provider_id,
                        defaults={'rules_hash': rules_hash})
        if not result.duplicate:
            count += len(result.meetings)
    # Advance only after every item was processed. A concurrent scan must not
    # rewind a newer cursor; committed messages remain idempotent on retries.
    EmailAccount.objects.filter(pk=account.pk, is_active=True,
        imap_uid_validity=account.imap_uid_validity,
        imap_last_uid=account.imap_last_uid).update(
            imap_uid_validity=next_validity, imap_last_uid=next_uid,
            last_scanned_at=_to_aware_dt(local_now()))
    return count


def scan_accounts(user=None):
    accounts = EmailAccount.objects.filter(is_active=True, user__is_active=True).select_related('user')
    if user is not None:
        accounts = accounts.filter(user=user)
    count, errors = 0, []
    for account in accounts:
        try:
            count += scan_account(account)
        except Exception:
            # Avoid recording passwords/server responses or message contents.
            logger.warning('Email scan failed for account id=%s; cursor retained.', account.pk)
            errors.append(account.pk)
    return count, errors


def worker_tick():
    close_old_connections()
    try:
        return scan_accounts()
    finally:
        close_old_connections()
