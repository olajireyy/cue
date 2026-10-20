"""Google OAuth and read-only Gmail API access without storing user passwords."""
import base64
import email
import email.utils
from datetime import datetime, timedelta, timezone as dt_timezone
from urllib.parse import urlencode

import httpx
from django.conf import settings
from django.core import signing
from django.utils import timezone

from cue.watchers.email_watcher import RawEmail, _decode_header_value, _extract_body

AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN_URL = 'https://oauth2.googleapis.com/token'
GMAIL_API = 'https://gmail.googleapis.com/gmail/v1'
GMAIL_READ_SCOPE = 'https://www.googleapis.com/auth/gmail.readonly'
SCOPES = f'openid email {GMAIL_READ_SCOPE}'
STATE_SALT = 'cue-google-oauth-v1'


def configured():
    return bool(settings.GOOGLE_OAUTH_CLIENT_ID and settings.GOOGLE_OAUTH_CLIENT_SECRET)


def authorization_url(user_id, redirect_uri, native_nonce=None):
    state = signing.dumps({'user_id': user_id, **({'native_nonce': native_nonce} if native_nonce else {})}, salt=STATE_SALT, compress=True)
    return AUTH_URL + '?' + urlencode({
        'client_id': settings.GOOGLE_OAUTH_CLIENT_ID,
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': SCOPES,
        'access_type': 'offline',
        'include_granted_scopes': 'true',
        'prompt': 'consent',
        'state': state,
    })


def read_state(value):
    return signing.loads(value, salt=STATE_SALT, max_age=600)


def exchange_code(code, redirect_uri):
    response = httpx.post(TOKEN_URL, data={
        'code': code,
        'client_id': settings.GOOGLE_OAUTH_CLIENT_ID,
        'client_secret': settings.GOOGLE_OAUTH_CLIENT_SECRET,
        'redirect_uri': redirect_uri,
        'grant_type': 'authorization_code',
    }, timeout=20)
    response.raise_for_status()
    return response.json()


def _refresh(account):
    response = httpx.post(TOKEN_URL, data={
        'client_id': settings.GOOGLE_OAUTH_CLIENT_ID,
        'client_secret': settings.GOOGLE_OAUTH_CLIENT_SECRET,
        'refresh_token': account.decrypted_refresh_token,
        'grant_type': 'refresh_token',
    }, timeout=20)
    response.raise_for_status()
    payload = response.json()
    account.oauth_access_token = payload['access_token']
    account.oauth_expires_at = timezone.now() + timedelta(seconds=max(60, int(payload.get('expires_in', 3600)) - 60))
    account.save(update_fields=['oauth_access_token', 'oauth_expires_at'])
    return payload['access_token']


def access_token(account):
    token = account.decrypted_access_token
    if token and account.oauth_expires_at and account.oauth_expires_at > timezone.now() + timedelta(seconds=30):
        return token
    return _refresh(account)


def gmail_profile(token):
    response = httpx.get(f'{GMAIL_API}/users/me/profile', headers={'Authorization': f'Bearer {token}'}, timeout=20)
    response.raise_for_status()
    return response.json()


def scan_rules_hash(user_id):
    import hashlib
    import json
    from dashboard.models import UserPreference
    pref = UserPreference.objects.filter(user_id=user_id).first()
    if pref is None:
        pref = UserPreference(user_id=user_id)
    # Use the same effective rules as ingestion, including normalized keyword rows.
    rules = [pref.get_trigger_list(), pref.get_ignore_list()]
    return hashlib.sha256(json.dumps(rules, ensure_ascii=False).encode()).hexdigest()


def fetch_gmail_messages(account, limit=100, *, rules_hash=None):
    token = access_token(account)
    headers = {'Authorization': f'Bearer {token}'}
    cutoff = int(account.created_at.timestamp())
    response = httpx.get(f'{GMAIL_API}/users/me/messages', headers=headers,
        params={'q': f'after:{cutoff}', 'maxResults': min(limit, 100)}, timeout=30)
    response.raise_for_status()
    from dashboard.models import GmailScanReceipt, Message
    items = response.json().get('messages', [])
    seen = set(Message.objects.filter(user_id=account.user_id, source=f'email:{account.pk}', provider_id__in=[item['id'] for item in items]).values_list('provider_id',flat=True))
    rules_hash = rules_hash or scan_rules_hash(account.user_id)
    seen.update(GmailScanReceipt.objects.filter(account=account, rules_hash=rules_hash,
        provider_id__in=[item['id'] for item in items]).values_list('provider_id', flat=True))
    results = []
    for item in reversed(items):
        if item['id'] in seen: continue
        detail = httpx.get(f"{GMAIL_API}/users/me/messages/{item['id']}", headers=headers,
            params={'format': 'raw'}, timeout=30)
        detail.raise_for_status()
        payload = detail.json()
        raw = base64.urlsafe_b64decode(payload['raw'] + '=' * (-len(payload['raw']) % 4))
        parsed = email.message_from_bytes(raw)
        try:
            received = email.utils.parsedate_to_datetime(parsed.get('Date', ''))
            if received.tzinfo is None:
                received = received.replace(tzinfo=dt_timezone.utc)
        except (TypeError, ValueError, AttributeError):
            received = datetime.fromtimestamp(int(payload.get('internalDate', '0')) / 1000, tz=dt_timezone.utc)
        results.append(RawEmail(
            sender=_decode_header_value(parsed.get('From', '')),
            subject=_decode_header_value(parsed.get('Subject', '')),
            body=_extract_body(parsed), received_at=received,
            message_id=parsed.get('Message-ID', '').strip() or f"gmail:{item['id']}",
            provider_id=item['id'],
        ))
    return results
