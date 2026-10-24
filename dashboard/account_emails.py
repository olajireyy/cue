"""Best-effort account notices, sent only after the account change commits."""
import logging
from datetime import timezone as datetime_timezone

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.html import format_html

logger = logging.getLogger(__name__)

EVENTS = {
    'created': (
        'Welcome to Cue — your account is ready',
        'Your Cue account has been created. Open Cue to finish setting up your meeting reminders.',
        'If you did not create this account, contact Cue support at cue.mails.cue@gmail.com.',
    ),
    'login': (
        'New sign-in to your Cue account',
        'Your Cue account was successfully signed in.',
        'If this was not you, open Cue directly and change your password in Settings. '
        'If you cannot sign in, use Forgot password on the sign-in screen.',
    ),
    'changed': (
        'Your Cue password was changed',
        'Your Cue account password has been changed from Settings.',
        'If this was not you, open Cue directly and use Forgot password to secure your account.',
    ),
    'reset': (
        'Your Cue password was reset',
        'Your Cue account password has been reset successfully.',
        'If this was not you, open Cue directly and use Forgot password to secure your account.',
    ),
}


def notify_account_event(user, event):
    """Snapshot recipient/content; a delivery failure must not fail authentication.

    This is a synchronous, bounded attempt after commit, not a durable email queue.
    No request headers, passwords, reset tokens or message content are included.
    """
    if not getattr(settings, 'CUE_ACCOUNT_EMAILS_ENABLED', True) or not user.email:
        return
    subject, description, advice = EVENTS[event]
    recipient = user.email
    name = user.get_full_name() or user.username
    occurred = timezone.now().astimezone(datetime_timezone.utc).strftime('%d %B %Y at %H:%M UTC')
    text = (
        f'Hello {name},\n\n{description}\n\nTime: {occurred}\n\n'
        f'{advice}\n\nCue will never ask you to send your password by email.\n\nThe Cue Team'
    )
    html = format_html(
        '<div style="font-family:Arial,sans-serif;color:#1e293b;max-width:520px;'
        'margin:auto;padding:28px;border:1px solid #e2e8f0;border-radius:12px">'
        '<h2 style="color:#0f766e">{}</h2><p>Hello {},</p><p>{}</p>'
        '<p>Time: {}</p><p>{}</p><p style="color:#64748b">'
        'Cue will never ask you to send your password by email.</p><p>The Cue Team</p></div>',
        subject, name, description, occurred, advice,
    )

    def deliver():
        try:
            sent = send_mail(subject, text, settings.DEFAULT_FROM_EMAIL, [recipient],
                             html_message=html, fail_silently=False)
            if sent != 1:
                logger.warning('Account email not accepted: event=%s', event)
        except Exception:
            # Avoid logging recipient, credentials or provider response content here.
            logger.warning('Account email delivery failed: event=%s', event)

    transaction.on_commit(deliver, using=user._state.db)
