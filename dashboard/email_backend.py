"""
HTTP Email Backend for Cue.
Sends emails via HTTPS (port 443) using Resend or SendGrid REST API,
bypassing cloud platform SMTP port blocks (e.g., Render Free tier blocking ports 25/465/587).
"""

import os
import re
import logging
import httpx
from django.core.mail.backends.base import BaseEmailBackend
from django.conf import settings

logger = logging.getLogger(__name__)


def _parse_email_address(full_from):
    """Extract display name and email address from 'Name <email@domain.com>' format."""
    match = re.match(r'^(.*?)\s*<([^>]+)>$', full_from.strip())
    if match:
        name = match.group(1).strip().strip('"\'')
        email = match.group(2).strip()
        return name, email
    return "", full_from.strip()


class HttpEmailBackend(BaseEmailBackend):
    def __init__(self, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently, **kwargs)
        self.brevo_api_key = (
            os.getenv('CUE_BREVO_API_KEY') or
            os.getenv('BREVO_API_KEY') or ''
        ).strip()
        self.resend_api_key = (
            os.getenv('CUE_RESEND_API_KEY') or
            os.getenv('RESEND_API_KEY') or ''
        ).strip()
        self.sendgrid_api_key = (
            os.getenv('CUE_SENDGRID_API_KEY') or
            os.getenv('SENDGRID_API_KEY') or ''
        ).strip()

    def send_messages(self, email_messages):
        if not email_messages:
            return 0

        sent_count = 0
        for msg in email_messages:
            try:
                if self.brevo_api_key:
                    self._send_brevo(msg)
                elif self.resend_api_key:
                    self._send_resend(msg)
                elif self.sendgrid_api_key:
                    self._send_sendgrid(msg)
                else:
                    raise ValueError(
                        "No HTTP email API key configured. Please set CUE_BREVO_API_KEY, CUE_RESEND_API_KEY, or CUE_SENDGRID_API_KEY."
                    )
                sent_count += 1
            except Exception as exc:
                logger.exception("HttpEmailBackend failed to send email: %s", exc)
                if not self.fail_silently:
                    raise exc

        return sent_count


    def _extract_html(self, message):
        """Extract HTML content from an EmailMultiAlternatives or EmailMessage instance."""
        for content, mimetype in getattr(message, 'alternatives', []):
            if mimetype == 'text/html':
                return content
        if getattr(message, 'content_subtype', '') == 'html':
            return message.body
        return None

    def _send_resend(self, message):
        html_content = self._extract_html(message)

        # Resend default testing sender is onboarding@resend.dev unless user has a verified custom domain
        from_email = getattr(settings, 'CUE_RESEND_FROM_EMAIL', '') or getattr(settings, 'DEFAULT_FROM_EMAIL', '')
        # If from_email is using an unverified domain like gmail.com or cue.local/cue.app, fallback to onboarding@resend.dev
        name, addr = _parse_email_address(from_email or 'Cue <onboarding@resend.dev>')
        if any(unverified in addr.lower() for unverified in ('@gmail.com', '@yahoo.com', '@cue.app', '@cue.local', 'localhost')):
            from_email = f"{name or 'Cue'} <onboarding@resend.dev>"

        payload = {
            "from": from_email,
            "to": list(message.to),
            "subject": message.subject,
            "text": message.body,
        }
        if html_content:
            payload["html"] = html_content

        response = httpx.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {self.resend_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=float(getattr(settings, 'EMAIL_TIMEOUT', 15.0)),
        )

        if response.status_code not in (200, 201, 202):
            err_msg = response.text
            try:
                data = response.json()
                err_msg = data.get('message') or data.get('error') or response.text
            except Exception:
                pass
            if response.status_code == 403 and 'testing emails' in err_msg.lower():
                err_msg = (
                    f"Resend is in testing mode: {err_msg} "
                    "To send to any email address without a custom domain, you can configure CUE_BREVO_API_KEY in Render, "
                    "or verify a custom domain at resend.com/domains."
                )
            raise RuntimeError(f"Resend API error ({response.status_code}): {err_msg}")

    def _send_brevo(self, message):
        html_content = self._extract_html(message)
        from_email = (
            getattr(message, 'from_email', '') or
            getattr(settings, 'CUE_BREVO_FROM_EMAIL', '') or
            getattr(settings, 'DEFAULT_FROM_EMAIL', '')
        )
        name, addr = _parse_email_address(from_email or 'Cue <cue.mails.cue@gmail.com>')
        if not addr or 'onboarding@resend.dev' in addr.lower():
            addr = (
                getattr(settings, 'CUE_BREVO_FROM_EMAIL', '') or
                getattr(settings, 'EMAIL_HOST_USER', '') or
                'cue.mails.cue@gmail.com'
            )

        to_list = []
        for recipient in message.to:
            r_name, r_addr = _parse_email_address(recipient)
            entry = {"email": r_addr}
            if r_name:
                entry["name"] = r_name
            to_list.append(entry)

        payload = {
            "sender": {"name": name or "Cue", "email": addr},
            "to": to_list,
            "subject": message.subject,
            "textContent": message.body,
        }
        if html_content:
            payload["htmlContent"] = html_content

        response = httpx.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={
                "api-key": self.brevo_api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json=payload,
            timeout=float(getattr(settings, 'EMAIL_TIMEOUT', 15.0)),
        )

        if response.status_code not in (200, 201, 202):
            err_msg = response.text
            try:
                data = response.json()
                err_msg = data.get('message') or data.get('error') or response.text
            except Exception:
                pass
            raise RuntimeError(f"Brevo API error ({response.status_code}): {err_msg}")

    def _send_sendgrid(self, message):
        html_content = self._extract_html(message)
        from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@cue.app')
        name, addr = _parse_email_address(from_email)

        contents = [{"type": "text/plain", "value": message.body}]
        if html_content:
            contents.append({"type": "text/html", "value": html_content})

        payload = {
            "personalizations": [{"to": [{"email": to_addr} for to_addr in message.to]}],
            "from": {"email": addr, "name": name or "Cue"},
            "subject": message.subject,
            "content": contents,
        }

        response = httpx.post(
            "https://api.sendgrid.com/v3/mail/send",
            headers={
                "Authorization": f"Bearer {self.sendgrid_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=float(getattr(settings, 'EMAIL_TIMEOUT', 15.0)),
        )

        if response.status_code not in (200, 201, 202):
            err_msg = response.text
            try:
                data = response.json()
                errors = data.get('errors', [])
                if errors and isinstance(errors, list):
                    err_msg = "; ".join(e.get('message', '') for e in errors)
            except Exception:
                pass
            raise RuntimeError(f"SendGrid API error ({response.status_code}): {err_msg}")
