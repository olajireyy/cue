"""
views.py - Django views for Cue SaaS Dashboard.
Supports user authentication, real-time message extraction,
WhatsApp linking (QR & pairing code), IMAP email integrations,
live in-browser audio alarm triggers, and user preference management.
"""

import os
import sys
import json
import base64
import subprocess
import re
from urllib.parse import urlsplit, urlparse
import httpx
from datetime import datetime, timedelta, timezone as datetime_timezone

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages as django_messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Q, OuterRef, Subquery, Case, When, Value, IntegerField, DateTimeField, F
from django.db.models.functions import Coalesce
from django.db import transaction
from django.conf import settings as django_settings
from django.utils import timezone
from django.core.signing import BadSignature, SignatureExpired
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from dashboard.account_emails import notify_account_event


def _is_api_request(request):
    """Check if the incoming request expects a JSON API response."""
    return (
        request.headers.get('x-requested-with') == 'XMLHttpRequest' or
        'application/json' in request.headers.get('Accept', '') or
        request.content_type == 'application/json' or
        request.path.startswith('/api/')
    )

def _get_request_json(request):
    """Safely extract JSON body or fallback to POST/GET dict."""
    if request.body:
        try:
            return json.loads(request.body.decode('utf-8'))
        except Exception:
            pass
    return request.POST


def _resolve_frontend_url(request):
    """
    Resolve the canonical frontend base URL for client redirects and email action links.
    Priority:
    1. Request Origin header if valid HTTP(S) URL.
    2. Request Referer header origin if valid HTTP(S) URL.
    3. Explicit CUE_FRONTEND_URL from settings if not localhost.
    4. Dynamically from request (Host + scheme, honoring proxy headers).
    5. Fallback CUE_FRONTEND_URL setting or http://localhost:5173.
    """
    # 1. Check client Origin header
    origin = (request.headers.get('Origin') or '').strip().rstrip('/')
    if origin and (origin.startswith('http://') or origin.startswith('https://')):
        parsed = urlparse(origin)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"

    # 2. Check client Referer header
    referer = (request.headers.get('Referer') or '').strip()
    if referer and (referer.startswith('http://') or referer.startswith('https://')):
        parsed = urlparse(referer)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"

    # 3. Explicit CUE_FRONTEND_URL from settings if not localhost
    configured = (getattr(django_settings, 'CUE_FRONTEND_URL', '') or '').strip().rstrip('/')
    if configured and not any(h in configured.lower() for h in ('localhost', '127.0.0.1')):
        return configured

    # 4. Derive dynamically from current request
    try:
        scheme = 'https' if (
            request.is_secure() or
            request.headers.get('x-forwarded-proto', '').lower() == 'https' or
            request.META.get('HTTP_X_FORWARDED_PROTO', '').lower() == 'https'
        ) else getattr(request, 'scheme', 'http')
        host = (
            request.headers.get('Host') or
            request.META.get('HTTP_HOST') or
            getattr(request, 'get_host', lambda: '')()
        )
        if host and not any(h in host.lower() for h in ('localhost', '127.0.0.1', 'testserver')):
            return f"{scheme}://{host}"
    except Exception:
        pass

    return configured or 'http://localhost:5173'


@require_GET
def api_auth_csrf(request):
    """Bootstrap CSRF for native clients before signing in."""
    from django.middleware.csrf import get_token
    return JsonResponse({'csrf_token': get_token(request)})


@require_GET
def api_downloads(request):
    """Small public link list; large installers are hosted outside Render."""
    verified_defaults = {
        'CUE_ANDROID_DOWNLOAD_URL': 'https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/6dfda8890839599a93daaf0dde286eaf9bae3a30/Cue-Android-v24.apk?inline=false',
        'CUE_WINDOWS_DOWNLOAD_URL': 'https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/6dfda8890839599a93daaf0dde286eaf9bae3a30/CueSetup-v0.2.10.exe?inline=false',
    }

    def public_url(name):
        value = os.environ.get(name, verified_defaults[name]).strip()
        if not value or any(char.isspace() for char in value):
            return ''
        try:
            parsed = urlsplit(value)
        except ValueError:
            return ''
        return value if parsed.scheme == 'https' and parsed.hostname and not parsed.username and not parsed.password else ''

    android = public_url('CUE_ANDROID_DOWNLOAD_URL')
    windows = public_url('CUE_WINDOWS_DOWNLOAD_URL')
    # An overridden link is not necessarily the verified build. Suppress update
    # prompts until its matching version is configured as well.
    android_code = 24 if (android == verified_defaults['CUE_ANDROID_DOWNLOAD_URL'] or 'Cue-Android-v24.apk' in android) else 0
    windows_version = '0.2.10' if (windows == verified_defaults['CUE_WINDOWS_DOWNLOAD_URL'] or 'CueSetup-v0.2.10.exe' in windows) else ''
    if android and not android_code:
        try:
            android_code = max(0, int(os.environ.get('CUE_ANDROID_VERSION_CODE', '0')))
        except ValueError:
            android_code = 0
    if windows and not windows_version:
        candidate = os.environ.get('CUE_WINDOWS_VERSION', '').strip()
        windows_version = candidate if re.fullmatch(r'\d+\.\d+\.\d+', candidate) else ''
    # A minimum is opt-in and cannot exceed the verified downloadable build.
    # Keep it at zero/empty until a client containing the required-update UI
    # has been released and its upgrade path has been checked on devices.
    try:
        android_minimum = int(os.environ.get('CUE_ANDROID_MIN_SUPPORTED_VERSION_CODE', '0'))
    except ValueError:
        android_minimum = 0
    if android_minimum < 0 or android_minimum > android_code:
        android_minimum = 0
    windows_minimum = os.environ.get('CUE_WINDOWS_MIN_SUPPORTED_VERSION', '').strip()
    if (not re.fullmatch(r'\d+\.\d+\.\d+', windows_minimum) or not windows_version or
            tuple(map(int, windows_minimum.split('.'))) > tuple(map(int, windows_version.split('.')))):
        windows_minimum = ''
    response = JsonResponse({
        'android': android,
        'windows': windows,
        'android_version_code': android_code,
        'windows_version': windows_version,
        'android_min_supported_version_code': android_minimum,
        'windows_min_supported_version': windows_minimum,
    })
    response['Cache-Control'] = 'public, max-age=300'
    return response

from dashboard.alarm_options import effective_options, validate_options, SOUNDS, event_countdown
from dashboard.models import Meeting, MeetingNotification, MeetingEvidence, Alarm, Message, UserPreference, EmailAccount, PushSubscription, NativePushDevice, _to_aware_dt, _to_naive_dt, format_reminder_interval, iso_datetime
from cue.extractor.preferences import UserPreferences
from cue.extractor import extract_meetings, should_scan
from cue.watchers.email_watcher import fetch_unseen_emails, test_email_connection
from cue.alarms.notifier import send_meeting_alert


def _display_alarm(meeting):
    alarms = [a for a in meeting.alarms.all() if a.kind == 'alarm']
    cutoff = timezone.now() - timedelta(minutes=15)
    live = [a for a in alarms if not a.triggered and a.remind_at >= cutoff]
    snoozed = [a for a in live if a.snoozed_at]
    return min(snoozed or live, key=lambda a: (a.remind_at, a.id), default=None) or max(alarms, key=lambda a: a.id, default=None)


def _schedule_state(queryset):
    """Classify before pagination; prefer a current snooze, then the next live cadence alarm."""
    latest = Alarm.objects.filter(meeting_id=OuterRef('pk'), kind='alarm').annotate(
        priority=Case(
            When(triggered=False, snoozed_at__isnull=False, remind_at__gte=timezone.now()-timedelta(minutes=15), then=Value(0)),
            When(triggered=False, remind_at__gte=timezone.now()-timedelta(minutes=15), then=Value(1)),
            default=Value(2), output_field=IntegerField()),
        pending_time=Case(When(triggered=False, then=F('remind_at')), output_field=DateTimeField()),
    ).order_by('priority', 'pending_time', '-id')
    now = timezone.now()
    queryset = queryset.annotate(
        latest_triggered=Subquery(latest.values('triggered')[:1]),
        latest_remind=Subquery(latest.values('remind_at')[:1]),
        latest_snoozed=Subquery(latest.values('snoozed_at')[:1]),
        event_end=Coalesce('ends_at', F('starts_at') + timedelta(hours=1), output_field=DateTimeField()),
    )
    return queryset.annotate(schedule_completed=Case(
        When(latest_triggered=1, then=Value(1)),
        When(latest_remind__lt=now - timedelta(minutes=15), then=Value(1)),
        When(latest_snoozed__isnull=False, then=Value(0)),
        When(event_end__lt=now, then=Value(1)),
        default=Value(0), output_field=IntegerField(),
    ))


def _get_or_create_user_prefs(user: User) -> UserPreference:
    """Retrieve or create UserPreference instance for a given user."""
    if not user or not getattr(user, 'is_authenticated', False):
        user = User.objects.first()
    pref, _ = UserPreference.objects.get_or_create(
        user=user,
        defaults={
            'reminder_minutes_before': 15,
            'default_reminder_tier': 'standard',
            'default_custom_advance': 'weekly',
            'default_custom_same_day': '2_hours',
            'auto_alarm': False,
            'trigger_keywords': "schedule, scheduled, meeting, standup, call, interview, sync, zoom, teams, lecture, class, webinar, presentation, catch up, reminder, deadline, consultation, discussion, training, 1:1",
            'ignore_keywords': "forwarded, out of office, auto-reply, unsubscribe, promo",
            'sound_enabled': True,
        }
    )
    return pref



def _to_user_preferences_obj(pref: UserPreference) -> UserPreferences:
    """Convert UserPreference Django model instance to extractor's UserPreferences dataclass."""
    return UserPreferences(
        trigger_keywords=pref.get_trigger_list(),
        ignore_keywords=pref.get_ignore_list(),
        reminder_minutes_before=pref.reminder_minutes_before,
        auto_alarm=pref.auto_alarm,
    )


def _calculate_regex_accuracy(user_filter):
    """Return exact extraction acceptance from explicit user reviews only."""
    accepted = Meeting.objects.filter(user_filter, review_outcome='accepted').count()
    corrected = Meeting.objects.filter(user_filter, review_outcome='corrected').count()
    rejected = Meeting.objects.filter(user_filter, review_outcome='rejected').count()
    pending = Meeting.objects.filter(user_filter, status='pending').count()
    total_reviewed = accepted + corrected + rejected

    if total_reviewed == 0:
        return {
            'rate': None,
            'display': '—',
            'sublabel': 'No reviewed detections yet',
            'accepted': 0,
            'corrected': 0,
            'rejected': 0,
            'pending': pending,
            'total_reviewed': 0,
            'is_measured': False,
        }

    score = accepted / total_reviewed * 100.0
    rate = round(score, 1)
    display_str = f"{int(rate)}%" if rate.is_integer() else f"{rate:.1f}%"
    sublabel_str = f"{accepted} exact of {total_reviewed} reviewed"

    return {
        'rate': rate,
        'display': display_str,
        'sublabel': sublabel_str,
        'accepted': accepted,
        'corrected': corrected,
        'rejected': rejected,
        'pending': pending,
        'total_reviewed': total_reviewed,
        'is_measured': True,
    }


def _meeting_review_label(m) -> str:
    if m.match_status == 'manual':
        return 'Manually added from review'
    labels = {
        'accepted': 'Accepted as extracted',
        'corrected': 'Corrected after review',
        'rejected': 'Rejected after review',
    }
    return labels.get(m.review_outcome, 'Awaiting review')


def _alarm_source_excerpt(meeting):
    source = meeting.source_message
    raw = (source.body if source and source.body else meeting.original_message) or ''
    cleaned = ' '.join(raw.split())
    return cleaned[:420].rstrip() + ('…' if len(cleaned) > 420 else '')


def _meeting_match_data(m):
    related = m.related_meeting
    evidence = []
    for item in m.evidence.select_related('message').order_by('id'):
        evidence.append({
            'id': item.id,
            'message_id': item.message_id,
            'decision': item.decision,
            'sender': item.message.sender or 'Unknown sender',
            'channel': item.message.channel_display,
            'body_snippet': item.message.body[:160],
            'body': item.message.body,
            'capture_status': item.message.capture_status,
            'received_at_display': item.message.received_at_display,
        })
    return {
        'match_status': m.match_status or 'unique',
        'match_confidence': round(float(m.match_confidence or 0), 3),
        'source_count': max(1, int(m.source_count or 1)),
        'source_evidence': evidence,
        'related_meeting': ({
            'id': related.id,
            'title': related.display_title,
            'starts_at': iso_datetime(related.starts_at),
            'starts_at_display': related.starts_at_display,
            'status': related.status,
            'location': related.location or '',
            'sender': related.sender_display,
            'group': related.group_display,
            'channel': related.channel_display,
            'original_message': related.source_message.body if related.source_message else (related.original_message or ''),
            'capture_status': related.source_message.capture_status if related.source_message else 'unverified',
            'received_at_display': related.received_at_display,
            'is_expired': bool(related.is_expired),
        } if related else None),
    }


from dashboard.daemon_manager import has_saved_whatsapp_session, ensure_whatsapp_daemon_running


def _get_session_dir(user_id=None):
    from dashboard.whatsapp_linking import session_path
    return str(session_path(user_id))

def _get_whatsapp_live_status(user_id=None):
    from dashboard.whatsapp_linking import get_whatsapp_status
    info = get_whatsapp_status(user_id)
    return dict(info, has_saved=info['has_saved'], status=info['daemon_status'], detail=info['status_detail'])

def _get_context_base(request):
    """Common context for sidebar badges and indicators."""
    user = request.user
    if user.is_authenticated:
        pref = _get_or_create_user_prefs(user)
        pending_count = Meeting.objects.filter(
            Q(user=user),
            status='pending'
        ).count()
        
        wa_info = _get_whatsapp_live_status(user.id)
        whatsapp_connected = wa_info['connected']
        whatsapp_alive = wa_info['alive']
        whatsapp_status = wa_info['status']
        
        email_count = EmailAccount.objects.filter(user=user, is_active=True).count()
        email_connected = email_count > 0

        # Avatar initials
        name = user.get_full_name() or user.username
        initials = "".join([part[0].upper() for part in name.split()[:2]]) if name else "CU"

        return {
            'user_pref': pref,
            'prefs': _to_user_preferences_obj(pref),
            'pending_count': pending_count,
            'whatsapp_connected': whatsapp_connected,
            'whatsapp_alive': whatsapp_alive,
            'whatsapp_status': whatsapp_status,
            'email_connected': email_connected,
            'user_initials': initials,
            'user_display_name': name,
            'auto_alarm': pref.auto_alarm,
        }
    return {
        'pending_count': 0,
        'whatsapp_connected': False,
        'email_connected': False,
        'user_initials': 'CU',
        'user_display_name': 'Guest',
        'auto_alarm': False,
    }


# ============================================================
# AUTHENTICATION VIEWS
# ============================================================

@csrf_exempt
def login_view(request):
    """User Login Page & API."""
    if request.user.is_authenticated and not _is_api_request(request):
        return redirect('dashboard')

    if request.method == 'POST':
        data = _get_request_json(request)
        username_or_email = data.get('username', '').strip()
        password = data.get('password', '').strip()
        next_url = data.get('next') or 'dashboard'

        user_match = User.objects.filter(
            Q(username__iexact=username_or_email) | Q(email__iexact=username_or_email)
        ).first()
        user_obj = authenticate(
            request,
            username=user_match.username if user_match else username_or_email,
            password=password,
        )

        if user_obj:
            login(request, user_obj)
            notify_account_event(user_obj, 'login')
            pref = _get_or_create_user_prefs(user_obj)
            name = user_obj.get_full_name() or user_obj.username
            initials = "".join([part[0].upper() for part in name.split()[:2]]) if name else "CU"

            if _is_api_request(request):
                return JsonResponse({
                    'success': True,
                    'user': {
                        'id': user_obj.id,
                        'username': user_obj.username,
                        'email': user_obj.email,
                        'display_name': name,
                        'initials': initials,
                        **_onboarding_state(pref),
                    },
                    'message': f'Welcome back, {name}!'
                })

            django_messages.success(request, f'Welcome back, {name}!')
            return redirect(next_url)
        else:
            account_missing = user_match is None
            error = 'No account found. Sign up to continue.' if account_missing else 'Incorrect password.'
            if _is_api_request(request):
                return JsonResponse({'success': False, 'error': error, 'code': 'account_not_found' if account_missing else 'invalid_password'}, status=400)
            django_messages.error(request, error)

    return render(request, 'dashboard/login.html', {'next': request.GET.get('next', '')})


@csrf_exempt
def register_view(request):
    """User Registration Page & API."""
    if request.user.is_authenticated and not _is_api_request(request):
        return redirect('dashboard')

    if request.method == 'POST':
        data = _get_request_json(request)
        full_name = data.get('full_name', '').strip()
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '').strip()

        if not username or not email or not password:
            if _is_api_request(request):
                return JsonResponse({'success': False, 'error': 'All fields are required.'}, status=400)
            django_messages.error(request, 'All fields are required.')
            return render(request, 'dashboard/register.html')

        if User.objects.filter(username__iexact=username).exists():
            if _is_api_request(request):
                return JsonResponse({'success': False, 'error': 'This username is already taken. Please choose another.'}, status=400)
            django_messages.error(request, 'This username is already taken. Please choose another.')
            return render(request, 'dashboard/register.html')

        if User.objects.filter(email__iexact=email).exists():
            if _is_api_request(request):
                return JsonResponse({'success': False, 'error': 'An account with this email already exists. Please log in.'}, status=400)
            django_messages.error(request, 'An account with this email already exists. Please log in.')
            return render(request, 'dashboard/register.html')

        # Split full name into first and last name
        name_parts = full_name.split(maxsplit=1)
        first_name = name_parts[0] if name_parts else username
        last_name = name_parts[1] if len(name_parts) > 1 else ''

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )

        pref = _get_or_create_user_prefs(user)
        pref.onboarding_completed = False
        pref.save(update_fields=['onboarding_completed'])
        login(request, user)
        notify_account_event(user, 'created')
        display_name = user.get_full_name() or user.username
        initials = "".join([part[0].upper() for part in display_name.split()[:2]]) if display_name else "CU"

        if _is_api_request(request):
            return JsonResponse({
                'success': True,
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'display_name': display_name,
                    'initials': initials,
                    **_onboarding_state(pref),
                },
                'message': f'Account created successfully! Welcome to Cue, {first_name}.'
            })

        django_messages.success(request, f'Account created successfully! Welcome to Cue, {first_name}.')
        return redirect('dashboard')

    return render(request, 'dashboard/register.html')


@csrf_exempt
def logout_view(request):
    """Log out user."""
    endpoint = _get_request_json(request).get('push_endpoint')
    if request.user.is_authenticated and isinstance(endpoint, str):
        PushSubscription.objects.filter(user=request.user, endpoint=endpoint).delete()
    logout(request)
    if _is_api_request(request):
        return JsonResponse({'success': True, 'message': 'You have been logged out.'})
    django_messages.info(request, 'You have been logged out.')
    return redirect('login')


@csrf_exempt
@require_GET
def api_password_reset_status(request):
    """Diagnostic check to inspect outbound email configuration without exposing secrets."""
    host_user = getattr(django_settings, 'EMAIL_HOST_USER', '')
    brevo_key = getattr(django_settings, 'CUE_BREVO_API_KEY', '')
    resend_key = getattr(django_settings, 'CUE_RESEND_API_KEY', '')
    sendgrid_key = getattr(django_settings, 'CUE_SENDGRID_API_KEY', '')
    has_api = bool(brevo_key or resend_key or sendgrid_key)
    api_provider = 'brevo' if brevo_key else ('resend' if resend_key else ('sendgrid' if sendgrid_key else ''))

    masked_user = ''
    if host_user and '@' in host_user:
        parts = host_user.split('@')
        masked_user = f"{parts[0][:2]}***@{parts[1]}"
    elif host_user:
        masked_user = f"{host_user[:2]}***"

    backend = getattr(django_settings, 'EMAIL_BACKEND', '')
    return JsonResponse({
        'configured': bool(has_api or host_user),
        'backend': backend.split('.')[-1],
        'api_provider': api_provider,
        'host': getattr(django_settings, 'EMAIL_HOST', ''),
        'port': getattr(django_settings, 'EMAIL_PORT', 587),
        'user_configured': masked_user,
        'tls': getattr(django_settings, 'EMAIL_USE_TLS', True),
        'default_from': getattr(django_settings, 'DEFAULT_FROM_EMAIL', ''),
    })


@csrf_exempt
@require_POST
def api_password_reset_request(request):
    """Initiate password reset by sending a one-time link to user's email."""
    data = _get_request_json(request)
    identifier = (data.get('email') or data.get('username') or '').strip()
    if not identifier:
        return JsonResponse({'success': False, 'error': 'Enter your email address or username.'}, status=400)

    user = User.objects.filter(
        Q(email__iexact=identifier) | Q(username__iexact=identifier),
        is_active=True
    ).first()

    if not user:
        return JsonResponse({
            'success': False,
            'error': 'No account found with that email address or username.'
        }, status=404)

    if not user.email:
        return JsonResponse({
            'success': False,
            'error': f'Account "{user.username}" does not have an email address associated with it.'
        }, status=400)

    # Check whether server has outbound email credentials configured
    backend = getattr(django_settings, 'EMAIL_BACKEND', '')
    is_test = 'locmem' in backend
    has_http_api = bool(
        getattr(django_settings, 'CUE_BREVO_API_KEY', '') or
        getattr(django_settings, 'CUE_RESEND_API_KEY', '') or
        getattr(django_settings, 'CUE_SENDGRID_API_KEY', '')
    )
    has_smtp = bool(django_settings.EMAIL_HOST_USER)
    if not has_http_api and not has_smtp and not is_test:
        return JsonResponse({
            'success': False,
            'error': 'Outbound email is not yet configured on the server. Please set CUE_BREVO_API_KEY or CUE_RESEND_API_KEY in your Render environment variables.'
        }, status=503)


    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)

    frontend_url = _resolve_frontend_url(request)
    reset_link = f"{frontend_url}/reset-password?uid={uid}&token={token}"
    name = user.get_full_name() or user.username
    subject = "Reset your Cue password"
    message_text = (
        f"Hello {name},\n\n"
        f"We received a request to reset your password for your Cue account.\n\n"
        f"Click the link below to set a new password:\n"
        f"{reset_link}\n\n"
        f"This link is valid for a limited time and can only be used once. "
        f"If you did not request a password reset, you can safely ignore this email.\n\n"
        f"— The Cue Team\n"
    )
    html_message = (
        f"<!DOCTYPE html>\n<html>\n"
        f"<body style=\"font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: #1e293b; background-color: #f8fafc; padding: 24px;\">\n"
        f"  <div style=\"max-width: 520px; margin: 0 auto; background: #ffffff; border-radius: 16px; border: 1px solid #e2e8f0; padding: 32px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);\">\n"
        f"    <h2 style=\"margin-top: 0; color: #0f172a; font-size: 20px; font-weight: 700;\">Reset your Cue password</h2>\n"
        f"    <p style=\"font-size: 14px; line-height: 1.6; color: #334155;\">Hello {name},</p>\n"
        f"    <p style=\"font-size: 14px; line-height: 1.6; color: #334155;\">We received a request to reset your password for your Cue account. Click the button below to choose a new password:</p>\n"
        f"    <div style=\"margin: 28px 0; text-align: center;\">\n"
        f"      <a href=\"{reset_link}\" style=\"background-color: #0d9488; color: #ffffff; padding: 12px 24px; border-radius: 10px; text-decoration: none; font-size: 14px; font-weight: 600; display: inline-block;\">Reset Password</a>\n"
        f"    </div>\n"
        f"    <p style=\"font-size: 12px; line-height: 1.6; color: #64748b;\">Or copy and paste this link into your browser:<br><a href=\"{reset_link}\" style=\"color: #0d9488; word-break: break-all;\">{reset_link}</a></p>\n"
        f"    <p style=\"font-size: 12px; line-height: 1.6; color: #64748b; margin-top: 24px; border-top: 1px solid #f1f5f9; padding-top: 16px;\">This link is valid for a limited time and can only be used once. If you did not make this request, you can safely ignore this message.</p>\n"
        f"  </div>\n</body>\n</html>"
    )

    try:
        send_mail(
            subject=subject,
            message=message_text,
            from_email=django_settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            html_message=html_message,
            fail_silently=False,
        )
    except Exception as exc:
        import logging
        logging.getLogger(__name__).exception("Failed to send password reset email: %s", exc)
        return JsonResponse({
            'success': False,
            'error': f'Failed to send email: {exc}'
        }, status=500)

    return JsonResponse({
        'success': True,
        'message': f'Password reset link has been sent to {user.email}. Please check your inbox (and spam folder).'
    })



@csrf_exempt
@require_POST
def api_password_reset_verify(request):
    """Verify that a password reset uid and token are currently valid."""
    data = _get_request_json(request)
    uid = data.get('uid', '').strip()
    token = data.get('token', '').strip()
    if not uid or not token:
        return JsonResponse({'valid': False, 'error': 'Missing reset token or user id.'}, status=400)

    try:
        user_id = force_str(urlsafe_base64_decode(uid))
        user = User.objects.filter(pk=user_id, is_active=True).first()
    except Exception:
        user = None

    if user and default_token_generator.check_token(user, token):
        return JsonResponse({'valid': True, 'username': user.username})

    return JsonResponse({'valid': False, 'error': 'This password reset link is invalid or has expired.'}, status=400)


@csrf_exempt
@require_POST
def api_password_reset_confirm(request):
    """Confirm password reset with valid token and new password."""
    data = _get_request_json(request)
    uid = data.get('uid', '').strip()
    token = data.get('token', '').strip()
    new_password = data.get('new_password', '').strip()

    if not uid or not token:
        return JsonResponse({'success': False, 'error': 'Missing reset token or user id.'}, status=400)
    if not new_password:
        return JsonResponse({'success': False, 'error': 'Enter a new password.'}, status=400)

    try:
        user_id = force_str(urlsafe_base64_decode(uid))
        user = User.objects.filter(pk=user_id, is_active=True).first()
    except Exception:
        user = None

    if not user or not default_token_generator.check_token(user, token):
        return JsonResponse({'success': False, 'error': 'This password reset link is invalid or has expired.'}, status=400)

    try:
        validate_password(new_password, user)
    except ValidationError as err:
        return JsonResponse({'success': False, 'error': '; '.join(err.messages)}, status=400)

    user.set_password(new_password)
    user.save()
    notify_account_event(user, 'reset')

    return JsonResponse({
        'success': True,
        'message': 'Password has been reset successfully. You can now log in with your new password.'
    })


@csrf_exempt
@require_POST
def api_change_password(request):
    """Update password for authenticated user."""
    if not request.user.is_authenticated:
        return JsonResponse({'success': False, 'error': 'Please sign in to continue.'}, status=401)

    data = _get_request_json(request)
    current_password = data.get('current_password', '')
    new_password = data.get('new_password', '').strip()

    if not current_password:
        return JsonResponse({'success': False, 'error': 'Please enter your current password.'}, status=400)
    if not new_password:
        return JsonResponse({'success': False, 'error': 'Please enter your new password.'}, status=400)

    if not request.user.check_password(current_password):
        return JsonResponse({'success': False, 'error': 'Current password is incorrect.'}, status=400)

    try:
        validate_password(new_password, request.user)
    except ValidationError as err:
        return JsonResponse({'success': False, 'error': '; '.join(err.messages)}, status=400)

    from django.contrib.auth import update_session_auth_hash
    request.user.set_password(new_password)
    request.user.save()
    update_session_auth_hash(request, request.user)
    notify_account_event(request.user, 'changed')

    return JsonResponse({
        'success': True,
        'message': 'Your password has been updated successfully.'
    })




def _onboarding_state(pref):
    return {field: getattr(pref, field) for field in (
        'onboarding_completed', 'onboarding_manual', 'rules_reviewed',
    )}


@csrf_exempt
@require_POST
def api_onboarding(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Please sign in to continue.'}, status=401)
    data = _get_request_json(request)
    action = data.get('action') if isinstance(data, dict) else None
    if action not in ('manual', 'complete'):
        return JsonResponse({'error': 'Choose a valid setup action.'}, status=400)
    pref = _get_or_create_user_prefs(request.user)
    if action == 'manual':
        pref.onboarding_manual = True
        pref.save(update_fields=['onboarding_manual'])
    elif not pref.onboarding_completed:
        if not pref.rules_reviewed:
            return JsonResponse({'error': 'Review and save your detection rules first.'}, status=400)
        has_source = pref.onboarding_manual or EmailAccount.objects.filter(
            user=request.user, is_active=True,
        ).exists()
        if not has_source:
            from dashboard.whatsapp_linking import get_whatsapp_status
            has_source = get_whatsapp_status(request.user.pk).get('connected', False)
        if not has_source:
            return JsonResponse({'error': 'Connect email or WhatsApp, or choose to paste a message.'}, status=400)
        pref.onboarding_completed = True
        pref.save(update_fields=['onboarding_completed'])
    return JsonResponse(_onboarding_state(pref))


def api_auth_me(request):
    """Return current authenticated user profile and preferences."""
    if request.user.is_authenticated:
        user = request.user
        pref = _get_or_create_user_prefs(user)
        name = user.get_full_name() or user.username
        initials = "".join([part[0].upper() for part in name.split()[:2]]) if name else "CU"
        return JsonResponse({
            'authenticated': True,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'display_name': name,
                'initials': initials,
                **_onboarding_state(pref),
            },
            'preferences': {
                'reminder_minutes_before': pref.reminder_minutes_before,
                'auto_alarm': pref.auto_alarm,
                'trigger_keywords': pref.trigger_keywords,
                'ignore_keywords': pref.ignore_keywords,
                'sound_enabled': pref.sound_enabled,
                'notification_sound': pref.notification_sound if pref else 'cue',
                'notice_repeat': pref.notice_repeat if pref else 'auto',
                'alarm_sound': pref.alarm_sound,
                'snooze_minutes': pref.snooze_minutes,
                'repeat_chime': pref.repeat_chime,
                'immersive_alarm': pref.immersive_alarm,
            }
        })
    return JsonResponse({
        'authenticated': False,
        'user': {
            'id': 1,
            'username': 'demo_user',
            'email': 'user@cue.app',
            'display_name': 'Cue User',
            'initials': 'CU'
        },
        'preferences': {
            'reminder_minutes_before': 15,
            'auto_alarm': False,
            'trigger_keywords': "schedule, scheduled, meeting, standup, call, interview, sync, zoom, teams, lecture, class, webinar, presentation, catch up, reminder, deadline, consultation, discussion, training, 1:1",
            'ignore_keywords': "forwarded, out of office, auto-reply, unsubscribe, promo",
            'sound_enabled': True,
            'alarm_sound': 'morning',
            'snooze_minutes': 5,
            'repeat_chime': True,
            'immersive_alarm': True,
        }
    })


# ============================================================
# MAIN DASHBOARD VIEWS
# ============================================================

@login_required(login_url='login')
def dashboard_view(request):
    """
    Main Overview Dashboard showing real user data.
    URL: /
    """
    context = _get_context_base(request)
    now = datetime.now()
    user = request.user

    # Determine greeting based on current time
    hour = now.hour
    if hour < 12:
        greeting_time = "morning"
    elif hour < 17:
        greeting_time = "afternoon"
    else:
        greeting_time = "evening"

    # User-scoped DB queries
    user_filter = Q(user=user)
    total_scanned = Message.objects.filter(user_filter).count()
    total_detected = Meeting.objects.filter(user_filter).count()
    active_alarms = Alarm.objects.filter(meeting__in=Meeting.objects.filter(user_filter), triggered=0).count()

    # Today's Timeline
    all_meetings = Meeting.objects.filter(user_filter, status__in=['pending', 'confirmed']).order_by('starts_at')
    today_timeline = []
    
    cat_meetings = 0
    cat_classes = 0
    cat_interviews = 0
    cat_others = 0

    for m in all_meetings:
        time_str = "TBD"
        countdown_badge = None
        category = "Meeting"
        
        try:
            m_time = m.starts_at_dt
            if m_time:
                time_str = m_time.strftime('%I:%M %p')
                diff = m_time - now
                mins = int(diff.total_seconds() / 60)
                if mins > 0:
                    if mins < 60:
                        countdown_badge = f"In {mins} min"
                    else:
                        hrs = mins // 60
                        rem_mins = mins % 60
                        countdown_badge = f"In {hrs}h {rem_mins}m" if rem_mins else f"In {hrs}h"
                else:
                    countdown_badge = "Started"
        except Exception:
            pass

        title_lower = m.title.lower()
        if "interview" in title_lower:
            category = "Interview"
            cat_interviews += 1
        elif "lecture" in title_lower or "class" in title_lower:
            category = "Class"
            cat_classes += 1
        elif "sync" in title_lower or "standup" in title_lower or "meeting" in title_lower:
            category = "Meeting"
            cat_meetings += 1
        else:
            cat_others += 1

        if len(today_timeline) < 6:
            today_timeline.append({
                'id': m.id,
                'title': m.display_title,
                'time_str': time_str,
                'location': m.location,
                'category': category,
                'countdown_badge': countdown_badge,
                'status': m.status,
            })

    # Donut Chart percentages
    total_chart = max(total_scanned, total_detected, 1)
    if total_scanned > total_detected:
        cat_others += (total_scanned - total_detected)
    
    pct_meetings = int((cat_meetings / total_chart) * 100) if total_chart else 0
    pct_classes = int((cat_classes / total_chart) * 100) if total_chart else 0
    pct_interviews = int((cat_interviews / total_chart) * 100) if total_chart else 0
    pct_others = max(0, 100 - (pct_meetings + pct_classes + pct_interviews))

    # Recent Detections
    recent_detections = []
    for m in Meeting.objects.filter(user_filter).order_by('-id')[:5]:
        time_display = "Recently"
        try:
            m_time = m.starts_at_dt
            if m_time:
                time_display = m_time.strftime('%I:%M %p')
        except Exception:
            pass

        source_label = "WhatsApp" if "whatsapp" in m.source.lower() else "Email" if "email" in m.source.lower() else "Direct Ingest"
        recent_detections.append({
            'meeting': m,
            'title': m.display_title,
            'keyword_display': m.keyword_display,
            'keyword_theme': m.keyword_theme,
            'sender_display': m.sender_display,
            'group_display': m.group_display,
            'source': m.source,
            'source_label': source_label,
            'time_display': time_display,
            'review_label': _meeting_review_label(m),
        })

    # Recent Activity stream
    recent_activity = []
    for m in Message.objects.filter(user_filter).order_by('-id')[:5]:
        source_label = "WhatsApp" if "whatsapp" in m.source.lower() else "Email" if "email" in m.source.lower() else "Direct"
        recent_activity.append({
            'text': f"From {m.sender or 'Contact'}: {m.body[:45]}",
            'source': source_label,
            'time': m.received_at_relative,
            'exact_time': m.received_at_display,
        })

    for a in Alarm.objects.filter(meeting__in=Meeting.objects.filter(user_filter)).order_by('-id')[:3]:
        time_display = "Scheduled"
        try:
            a_time = a.remind_at_dt
            if a_time:
                time_display = a_time.strftime('%I:%M %p')
        except Exception:
            pass
        recent_activity.insert(0, {
            'text': f"Alarm set for {a.meeting.title if a.meeting else 'Meeting'}",
            'source': "Alarm",
            'time': time_display,
            'exact_time': a.remind_at_display if hasattr(a, 'remind_at_display') else time_display,
            'is_alarm': True,
        })

    confirmed_meetings = Meeting.objects.filter(user_filter, status='confirmed').order_by('starts_at')[:4]
    accuracy_data = _calculate_regex_accuracy(user_filter)

    context.update({
        'greeting_time': greeting_time,
        'total_scanned_count': total_scanned,
        'total_detected_count': total_detected,
        'active_alarms_count': active_alarms,
        'accuracy': accuracy_data,
        'today_timeline': today_timeline,
        'recent_detections': recent_detections,
        'recent_activity': recent_activity[:5],
        'confirmed_meetings': confirmed_meetings,
        'cat_meetings': cat_meetings,
        'cat_classes': cat_classes,
        'cat_interviews': cat_interviews,
        'cat_others': cat_others,
        'pct_meetings': pct_meetings,
        'pct_classes': pct_classes,
        'pct_interviews': pct_interviews,
        'pct_others': pct_others,
    })

    return render(request, 'dashboard/dashboard.html', context)


@login_required(login_url='login')
def inbox_view(request):
    """
    Inbox — lists all pending meetings for confirmation.
    URL: /inbox/
    """
    context = _get_context_base(request)
    user_filter = Q(user=request.user) | Q(user__isnull=True)
    pending = Meeting.objects.filter(user_filter, status='pending').order_by('starts_at')
    context['meetings'] = pending
    return render(request, 'dashboard/inbox.html', context)


@login_required(login_url='login')
def upcoming_view(request):
    """
    Upcoming Schedule — confirmed meetings timeline.
    URL: /upcoming/
    """
    context = _get_context_base(request)
    user_filter = Q(user=request.user) | Q(user__isnull=True)
    confirmed = Meeting.objects.filter(user_filter, status='confirmed').order_by('starts_at')
    context['confirmed_meetings'] = confirmed
    return render(request, 'dashboard/upcoming.html', context)


@login_required(login_url='login')
def alarms_view(request):
    """
    Alarms — manage active reminders.
    URL: /alarms/
    """
    context = _get_context_base(request)
    user_filter = Q(user=request.user) | Q(user__isnull=True)
    confirmed = Meeting.objects.filter(user_filter, status='confirmed').order_by('starts_at')
    context['confirmed_meetings'] = confirmed
    context['reminder_minutes'] = context['prefs'].reminder_minutes_before
    return render(request, 'dashboard/alarms.html', context)


@login_required(login_url='login')
def history_view(request):
    """
    History — all scanned incoming messages.
    URL: /history/
    """
    context = _get_context_base(request)
    user_filter = Q(user=request.user) | Q(user__isnull=True)
    messages_list = Message.objects.filter(user_filter).order_by('-id')[:100]
    context['raw_messages'] = messages_list
    return render(request, 'dashboard/history.html', context)


@csrf_exempt
def clear_history_view(request):
    """Clear ONLY the scanned message history logs, preserving inbox meetings and active alarms."""
    user = request.user if request.user.is_authenticated else None
    user_filter = Q(user=user)

    messages_count, _ = Message.objects.filter(user_filter).delete()
    msg = f'Message history cleared ({messages_count} log(s) removed).'

    if _is_api_request(request):
        return JsonResponse({'success': True, 'deleted_count': messages_count, 'message': msg})

    django_messages.success(
        request,
        f'{msg} Your inbox meetings and active alarms remain saved.'
    )
    return redirect('history')


@csrf_exempt
def reset_all_data_view(request):
    """Full application reset (Danger Zone): clears all messages, meetings, and alarms for user."""
    user = request.user if request.user.is_authenticated else None
    user_filter = Q(user=user)

    user_meetings = Meeting.objects.filter(user_filter)
    alarms_count, _ = Alarm.objects.filter(meeting__in=user_meetings).delete()
    meetings_count, _ = user_meetings.delete()
    messages_count, _ = Message.objects.filter(user_filter).delete()
    from dashboard.models import GmailScanReceipt
    GmailScanReceipt.objects.filter(account__user=user).delete()

    msg = f'All app data reset: {messages_count} message(s), {meetings_count} meeting(s), and {alarms_count} alarm(s) deleted.'

    if _is_api_request(request):
        return JsonResponse({
            'success': True,
            'deleted_messages': messages_count,
            'deleted_meetings': meetings_count,
            'deleted_alarms': alarms_count,
            'message': msg
        })

    django_messages.success(request, msg)
    return redirect(request.META.get('HTTP_REFERER', 'settings'))


@csrf_exempt
def delete_message_view(request, message_id):
    """Delete an individual message from history."""
    user = request.user if request.user.is_authenticated else None
    user_filter = Q(user=user)
    msg = get_object_or_404(Message.objects.filter(user_filter), id=message_id)
    msg.delete()

    if _is_api_request(request):
        return JsonResponse({'success': True, 'message_id': message_id, 'message': 'Message removed from history.'})

    django_messages.info(request, 'Message removed from history.')
    return redirect('history')


@login_required(login_url='login')
def rules_view(request):
    """
    Rules — configure trigger and ignore keywords.
    URL: /rules/
    """
    context = _get_context_base(request)
    pref = context['user_pref']
    context['trigger_keywords_str'] = pref.trigger_keywords
    context['ignore_keywords_str'] = pref.ignore_keywords
    return render(request, 'dashboard/rules.html', context)


@login_required(login_url='login')
def integrations_view(request):
    return redirect('http://localhost:5173/integrations')


@csrf_exempt
def settings_view(request):
    """
    Settings — preferences, reminder duration, auto-alarm mode.
    URL: /settings/
    """
    user = request.user if request.user.is_authenticated else None
    pref = _get_or_create_user_prefs(user) if user else None

    if request.method == 'GET' and _is_api_request(request):
        return JsonResponse({
            'success': True,
            'reminder_minutes_before': pref.reminder_minutes_before if pref else 15,
            'auto_alarm': pref.auto_alarm if pref else False,
            'trigger_keywords': pref.trigger_keywords if pref else "",
            'ignore_keywords': pref.ignore_keywords if pref else "",
            'sound_enabled': pref.sound_enabled if pref else True
        })

    if request.method == 'POST':
        data = _get_request_json(request)
        trigger_raw = data.get('trigger_keywords', '').strip()
        ignore_raw = data.get('ignore_keywords', '').strip()
        reminder = data.get('reminder_minutes', data.get('reminder_minutes_before', '15'))
        if isinstance(reminder, bool) or not str(reminder).isdigit() or int(reminder) > 30:
            return JsonResponse({'error': 'Choose an advance alert from Off to 30 minutes.'}, status=400)
        auto_alarm = data.get('auto_alarm') in ['on', 'true', True]
        sound_enabled = data.get('sound_enabled', True) in ['on', 'true', True]

        if pref:
            if 'trigger_keywords' in data:
                pref.trigger_keywords = trigger_raw
            if 'ignore_keywords' in data:
                pref.ignore_keywords = ignore_raw
            try:
                pref.reminder_minutes_before = int(reminder)
            except ValueError:
                pref.reminder_minutes_before = 15
            pref.auto_alarm = auto_alarm
            pref.sound_enabled = sound_enabled
            pref.save()

        if _is_api_request(request):
            return JsonResponse({
                'success': True,
                'message': 'Preferences updated successfully!',
                'preferences': {
                    'reminder_minutes_before': pref.reminder_minutes_before if pref else 15,
                    'auto_alarm': pref.auto_alarm if pref else False,
                    'trigger_keywords': pref.trigger_keywords if pref else "",
                    'ignore_keywords': pref.ignore_keywords if pref else "",
                    'sound_enabled': pref.sound_enabled if pref else True
                }
            })

        django_messages.success(request, 'Preferences updated successfully!')
        return redirect('settings')

    return redirect(f"{_resolve_frontend_url(request)}/settings")


# ============================================================
# MEETING ACTIONS & QUICK SCAN
# ============================================================

@csrf_exempt
@transaction.atomic
def confirm_view(request, meeting_id):
    """Confirm a meeting, optionally update location, and create an alarm."""
    user = request.user if request.user.is_authenticated else None
    meeting = get_object_or_404(Meeting, id=meeting_id, user=request.user)

    # Cannot confirm or schedule what has already passed
    if meeting.is_expired:
        msg = f'Cannot confirm or schedule "{meeting.title}" because this event has already concluded.'
        if _is_api_request(request):
            return JsonResponse({
                'status': 'expired',
                'success': False,
                'error': msg,
                'message': msg,
                'meeting_id': meeting_id
            }, status=400)
        django_messages.warning(request, msg)
        return redirect(request.META.get('HTTP_REFERER', 'inbox'))

    meeting.status = 'confirmed'
    if not meeting.user and user:
        meeting.user = user

    corrected_on_confirm = bool(meeting.is_edited)
    if request.method == 'POST':
        data = _get_request_json(request)
        new_loc = data.get('location')
        if new_loc is not None:
            clean_loc = new_loc.strip()
            if clean_loc != (meeting.location or ''):
                if not meeting.is_edited:
                    meeting.original_title = meeting.title
                    meeting.original_starts_at = meeting.starts_at
                    meeting.original_location = meeting.location or ''
                meeting.location = clean_loc
                meeting.is_edited = True
                corrected_on_confirm = True

    if meeting.match_status != 'manual':
        meeting.review_outcome = 'corrected' if corrected_on_confirm else 'accepted'
    if meeting.match_status == 'possible_duplicate':
        meeting.match_status = 'kept_separate'
        meeting.related_meeting = None

    meeting.save()

    from dashboard.services import preferences_for, schedule_reminder
    pref = preferences_for(user)
    schedule_reminder(meeting, pref.reminder_minutes_before)
    _notify_alarm_change(request.user.pk)
    msg = f'Meeting "{meeting.title}" confirmed!'

    if _is_api_request(request):
        return JsonResponse({'status': 'confirmed', 'success': True, 'message': msg, 'meeting_id': meeting_id})

    django_messages.success(request, msg)
    return redirect(request.META.get('HTTP_REFERER', 'inbox'))


@csrf_exempt
@transaction.atomic
def dismiss_view(request, meeting_id):
    """Dismiss a pending meeting."""
    meeting = get_object_or_404(Meeting, id=meeting_id, user=request.user)
    meeting.status = 'dismissed'
    if meeting.match_status != 'manual':
        meeting.review_outcome = 'rejected'
    meeting.save()
    meeting.alarms.filter(triggered=0).update(triggered=1)
    _notify_alarm_change(request.user.pk)
    msg = f'Dismissed: {meeting.title}'

    if _is_api_request(request):
        return JsonResponse({'status': 'dismissed', 'success': True, 'message': msg, 'meeting_id': meeting_id})

    django_messages.info(request, msg)
    return redirect(request.META.get('HTTP_REFERER', 'inbox'))


@csrf_exempt
@transaction.atomic
def merge_meeting_view(request, meeting_id):
    """Merge a user-confirmed duplicate into its suggested existing event."""
    meeting = get_object_or_404(Meeting, id=meeting_id, user=request.user, status='pending')
    target = meeting.related_meeting
    if meeting.match_status != 'possible_duplicate' or not target or target.user_id != request.user.id:
        return JsonResponse({'success': False, 'message': 'This meeting has no duplicate suggestion to merge.'}, status=409)

    for evidence in meeting.evidence.select_related('message'):
        MeetingEvidence.objects.update_or_create(
            meeting=target, message=evidence.message,
            defaults={
                'decision': 'merged',
                'extracted_title': evidence.extracted_title,
                'extracted_starts_at': evidence.extracted_starts_at,
                'extracted_location': evidence.extracted_location,
                'confidence': max(evidence.confidence, meeting.match_confidence),
            },
        )
    target.source_count = max(target.source_count, target.evidence.values('message_id').distinct().count())
    target.match_status = 'merged'
    target.match_confidence = max(target.match_confidence, meeting.match_confidence)
    target.save(update_fields=['source_count', 'match_status', 'match_confidence'])
    title = target.title
    meeting.delete()
    return JsonResponse({
        'success': True, 'status': 'merged', 'meeting_id': target.id,
        'message': f'Merged as another source for "{title}".',
    })


@csrf_exempt
def quick_scan_message_view(request):
    """Ingest a pasted message through the same service as connected accounts."""
    from dashboard.services import ingest_message
    data = _get_request_json(request)
    if not isinstance(data, dict) and not hasattr(data, 'get'):
        return JsonResponse({'success': False, 'error': 'Expected a JSON object.'}, status=400)
    text = data.get('message_text', data.get('text', ''))
    sender = data.get('sender_name', data.get('sender', 'Direct Ingest'))
    source = data.get('source_name', data.get('source', 'direct'))
    if not all(isinstance(v, str) for v in (text, sender, source)) or not text.strip():
        return JsonResponse({'success': False, 'error': 'Please enter message text to scan.'}, status=400)
    result = ingest_message(user=request.user, source=source.strip() or 'direct',
                            sender=sender.strip(), body=text.strip())
    meetings = [{
        'id': m.id, 'title': m.display_title, 'starts_at': iso_datetime(m.starts_at),
        'starts_at_display': m.starts_at_display, 'location': m.location or '',
        'source': m.source, 'sender': m.sender_display, 'group': m.group_display,
        'channel': m.channel_display, 'status': m.status, 'keyword': m.keyword_display,
        'keyword_theme': m.keyword_theme,
    } for m in result.meetings]
    if meetings:
        message = f'Detected {len(meetings)} event(s).'
    elif result.message:
        message = 'Important message saved to history. No event date/time was detected.'
    else:
        message = 'No matching keywords were found.'
    return JsonResponse({'success': True, 'extracted_count': len(meetings),
                         'meetings': meetings, 'message': message})


def whatsapp_status_api(request):
    from dashboard.whatsapp_linking import get_whatsapp_status
    response = JsonResponse(get_whatsapp_status(request.user.pk))
    response['Cache-Control'] = 'no-store'
    return response


def _whatsapp_action(request, action):
    from dashboard.whatsapp_linking import link_session, LinkingError
    data = _get_request_json(request)
    if not hasattr(data, 'get'):
        return JsonResponse({'success': False, 'message': 'Expected a JSON object.'}, status=400)
    try:
        pairing = {
            'country_iso': data.get('country_iso'),
            'country_name': data.get('country_name'),
            'country_calling_code': data.get('country_calling_code'),
            'national_number': data.get('national_number'),
        } if action == 'pair' else None
        result = link_session(request.user.pk, action, data.get('phone_number'), pairing)
        return JsonResponse(result, status=200 if action == 'disconnect' else 202)
    except LinkingError as exc:
        return JsonResponse({'success': False, 'message': str(exc)}, status=exc.status)
    except OSError:
        return JsonResponse({'success': False, 'message': 'Could not update this WhatsApp session. Please retry.'}, status=503)


@csrf_exempt
def whatsapp_connect_view(request):
    return _whatsapp_action(request, 'qr')


@csrf_exempt
def whatsapp_restart_view(request):
    return _whatsapp_action(request, 'restart')


@csrf_exempt
def whatsapp_pair_code_view(request):
    return _whatsapp_action(request, 'pair')


@csrf_exempt
def whatsapp_disconnect_view(request):
    return _whatsapp_action(request, 'disconnect')


@csrf_exempt
def email_auth_view(request):
    """
    Authenticate and save an email account directly from the UI into the database for this user.
    """
    user = request.user if request.user.is_authenticated else User.objects.first()
    data = _get_request_json(request)

    host = data.get('host', '').strip()
    email_addr = data.get('email', '').strip()
    password = data.get('password', '').strip()
    port_str = str(data.get('port', '993')).strip()
    name = data.get('name', 'My Email').strip()

    try:
        port = int(port_str)
    except ValueError:
        port = 993

    if not host or not email_addr or not password:
        if _is_api_request(request):
            return JsonResponse({'success': False, 'message': 'Please provide host, email, and password.'}, status=400)
        django_messages.warning(request, 'Please provide the IMAP host, email address, and password.')
        return redirect('integrations')

    # Test authentication directly with the email server
    success, msg = test_email_connection(host, email_addr, password, port)

    if success:
        acc, _ = EmailAccount.objects.update_or_create(
            user=user,
            email=email_addr,
            defaults={
                'name': name,
                'host': host,
                'port': port,
                'password': password,
                'is_active': True,
            }
        )
        if _is_api_request(request):
            return JsonResponse({
                'success': True,
                'message': f'Authentication Successful! {email_addr} is now linked and active.',
                'account': {
                    'id': acc.id,
                    'name': acc.name,
                    'email': acc.email,
                    'host': acc.host,
                    'port': acc.port,
                    'is_active': acc.is_active
                }
            })
        django_messages.success(request, f'Authentication Successful! {email_addr} is now linked and active.')
    else:
        if _is_api_request(request):
            return JsonResponse({'success': False, 'message': msg}, status=400)
        django_messages.warning(request, msg)

    return redirect('integrations')


@login_required
def google_email_connect_view(request):
    """Start Google's authorization-code flow for read-only Gmail access."""
    from dashboard.gmail_oauth import authorization_url, configured
    if not configured():
        return JsonResponse({
            'success': False,
            'message': 'Google linking is not configured on this server yet.',
        }, status=503)
    redirect_uri = request.build_absolute_uri('/api/email/google/callback/')
    if request.GET.get('native') == '1':
        import secrets
        from dashboard.models import GoogleLinkAttempt
        GoogleLinkAttempt.objects.filter(user=request.user, created_at__lt=timezone.now()-timedelta(minutes=10)).delete()
        nonce = secrets.token_urlsafe(32)
        GoogleLinkAttempt.objects.create(token=nonce,user=request.user)
        return JsonResponse({'authorization_url':authorization_url(request.user.pk,redirect_uri,native_nonce=nonce)})
    return redirect(authorization_url(request.user.pk, redirect_uri))


def google_email_callback_view(request):
    """Exchange Google's code and store encrypted OAuth credentials for this user."""
    from dashboard.gmail_oauth import GMAIL_READ_SCOPE, exchange_code, gmail_profile, read_state
    from django.http import HttpResponse
    from dashboard.models import GoogleLinkAttempt
    native = False
    def finish(result):
        if native and result == 'missing_read_permission':
            return HttpResponse('<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><title>Cue Gmail linking</title><main style="font:18px system-ui;padding:40px;max-width:480px;margin:auto"><h1>Gmail read permission required</h1><p>Cue needs permission to read your Gmail messages to detect events. Return to Cue, choose Continue with Gmail again, and allow read access on Google&#39;s consent screen.</p><a href="cue://open/integrations?gmail=missing_read_permission">Return to Cue</a></main>')
        if native:
            return HttpResponse('<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><title>Cue Gmail linking</title><main style="font:18px system-ui;padding:40px;max-width:480px;margin:auto"><h1>'+('Gmail connected' if result=='connected' else 'Gmail linking '+result.replace('_',' '))+'</h1><p>Return to Cue to see your connection.</p><a href="cue://open/integrations?gmail='+result+'">Return to Cue</a></main>')
        return redirect('/integrations?gmail='+result)
    try:
        state = read_state(request.GET.get('state', ''))
        if state.get('native_nonce'):
            with transaction.atomic():
                attempt = GoogleLinkAttempt.objects.select_for_update().filter(token=state['native_nonce'], user_id=state.get('user_id'), created_at__gte=timezone.now()-timedelta(minutes=10)).select_related('user').first()
                if not attempt or not attempt.user.is_active: raise BadSignature('Expired link attempt')
                user = attempt.user
                attempt.delete()
            native = True
        else:
            if not request.user.is_authenticated or state.get('user_id') != request.user.pk:
                raise BadSignature('OAuth user mismatch.')
            user = request.user
        if request.GET.get('error'): return finish('cancelled')
        redirect_uri = request.build_absolute_uri('/api/email/google/callback/')
        token = exchange_code(request.GET.get('code', ''), redirect_uri)
        granted_scope = token.get('scope')
        if not isinstance(granted_scope, str) or GMAIL_READ_SCOPE not in granted_scope.split():
            return finish('missing_read_permission')
        profile = gmail_profile(token['access_token'])
        email_addr = profile['emailAddress'].strip().lower()
        existing = EmailAccount.objects.filter(user=user, email=email_addr).first()
        refresh_token = token.get('refresh_token') or (existing.decrypted_refresh_token if existing else '')
        if not refresh_token:
            return finish('missing_refresh_token')
        expiry = timezone.now() + timedelta(seconds=max(60, int(token.get('expires_in', 3600)) - 60))
        account = existing or EmailAccount(user=user, email=email_addr)
        account.name = 'Gmail'
        account.host = 'gmail.googleapis.com'
        account.port = 443
        account.password = ''
        account.auth_type = 'google'
        account.oauth_access_token = token['access_token']
        account.oauth_refresh_token = refresh_token
        account.oauth_expires_at = expiry
        account.is_active = True
        account.save()
    except (BadSignature, SignatureExpired, KeyError, ValueError, httpx.HTTPError):
        return finish('failed')
    return finish('connected')


@csrf_exempt
def email_scan_now_view(request):
    from dashboard.email_scanner import scan_accounts
    if not EmailAccount.objects.filter(user=request.user, is_active=True).exists():
        return JsonResponse({'success': False, 'message': 'No active email accounts configured.'}, status=400)
    found, errors = scan_accounts(request.user)
    return JsonResponse({
        'success': not errors, 'found_count': found,
        'message': (f'{len(errors)} account(s) could not be scanned. Check the connection and try again.'
                    if errors else f'Email scan complete! Found {found} new event(s).'),
    }, status=502 if errors else 200)


def api_email_accounts_list(request):
    """Return all configured IMAP email accounts for user."""
    user = request.user if request.user.is_authenticated else None
    accounts = EmailAccount.objects.filter(user=user) if user else EmailAccount.objects.all()
    data = []
    for acc in accounts:
        last_scanned = acc.last_scanned_at.isoformat() if hasattr(acc.last_scanned_at, 'isoformat') else (str(acc.last_scanned_at) if acc.last_scanned_at else None)
        created = acc.created_at.isoformat() if hasattr(acc.created_at, 'isoformat') else (str(acc.created_at) if acc.created_at else None)
        data.append({
            'id': acc.id,
            'name': acc.name,
            'email': acc.email,
            'host': acc.host,
            'port': acc.port,
            'auth_type': acc.auth_type,
            'is_active': acc.is_active,
            'last_scanned_at': last_scanned,
            'last_scanned_display': acc.last_scanned_display,
            'created_at': created
        })
    return JsonResponse({'accounts': data, 'count': len(data)})


@csrf_exempt
def api_email_account_delete(request, account_id):
    """Delete a linked email account."""
    user = request.user if request.user.is_authenticated else None
    acc = get_object_or_404(EmailAccount.objects.filter(user=user) if user else EmailAccount.objects.all(), id=account_id)
    acc.delete()
    return JsonResponse({'success': True, 'account_id': account_id, 'message': 'Email account removed.'})


# ============================================================
# LIVE IN-BROWSER ALARMS API
# ============================================================

def alarms_due_api(request):
    """
    API endpoint queried by the browser every 10-15 seconds to check for due alarms.
    Returns list of alarms that need to fire right now with meeting details and sound chime.
    """
    user = request.user if request.user.is_authenticated else None
    pref = _get_or_create_user_prefs(user) if user else None
    now = datetime.now()

    user_filter = Q(user=user)
    due_alarms_qs = Alarm.objects.filter(
        meeting__in=Meeting.objects.filter(user_filter),
        meeting__status='confirmed',
        remind_at__lte=timezone.now(),
        triggered=0
    ).select_related('meeting', 'meeting__source_message')

    alarms_data = []
    stale_alarms = []

    for a in due_alarms_qs:
        m = a.meeting
        m_dt = m.starts_at_dt
        if a.remind_at_dt < (now - timedelta(minutes=2)):
            stale_alarms.append(a)
            continue

        alarms_data.append({
            'alarm_id': a.id,
            'kind': a.kind,
            'event_at': int(m.starts_at.timestamp()*1000),
            'event_countdown': event_countdown(m.starts_at),
            'automatic_snooze_count': a.automatic_snooze_count,
            'alarm_options': effective_options(m, pref),
            'meeting_id': m.id,
            'title': m.display_title,
            'source_caption': m.source_caption,
            'source_excerpt': _alarm_source_excerpt(m),
            'starts_at_display': m.starts_at_display,
            'location': m.location or '',
            'remind_at': iso_datetime(a.remind_at),
            'remind_at_utc': timezone.make_aware(a.remind_at_dt, timezone.get_default_timezone()).astimezone(datetime_timezone.utc).isoformat() if a.remind_at_dt else None,
        })

    if stale_alarms:
        Alarm.objects.filter(id__in=[a.id for a in stale_alarms]).update(triggered=1)

    return JsonResponse({
        'due_alarms': alarms_data,
        'sound_enabled': pref.sound_enabled if pref else True,
        'notification_sound': pref.notification_sound if pref else 'cue',
                'notice_repeat': pref.notice_repeat if pref else 'auto',
        'alarm_sound': pref.alarm_sound if pref else 'morning',
        'snooze_minutes': pref.snooze_minutes if pref else 5,
        'repeat_chime': pref.repeat_chime if pref else True,
        'immersive_alarm': pref.immersive_alarm if pref else True,
                **effective_options(None,pref),
    })


def _notify_alarm_change(user_id):
    from dashboard.native_push import notify_alarm_state
    transaction.on_commit(lambda: notify_alarm_state(user_id))


@csrf_exempt
def alarm_dismiss_api(request, alarm_id):
    """Mark an alarm as acknowledged/dismissed."""
    try:
        alarm = Alarm.objects.get(id=alarm_id, meeting__user=request.user)
        alarm.triggered = True
        alarm.acknowledged_at = timezone.now()
        alarm.save(update_fields=['triggered', 'acknowledged_at'])
        _notify_alarm_change(request.user.pk)
        return JsonResponse({'success': True, 'alarm_id': alarm_id})
    except Alarm.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Alarm not found'}, status=404)


@login_required
@require_POST
@transaction.atomic
def alarm_cancel_event_api(request, alarm_id):
    alarm = get_object_or_404(Alarm.objects.select_for_update(), pk=alarm_id, meeting__user=request.user)
    alarm.meeting.alarms.filter(triggered=False).update(triggered=True, acknowledged_at=timezone.now())
    _notify_alarm_change(request.user.pk)
    return JsonResponse({'success': True})


@csrf_exempt
def alarm_snooze_api(request, alarm_id):
    """Snooze an alarm by N minutes (default 5 min)."""
    data = _get_request_json(request)
    owned_alarm = get_object_or_404(Alarm, pk=alarm_id, meeting__user=request.user)
    if owned_alarm.kind != 'alarm':
        return JsonResponse({'error': 'Only actual alarms have snooze controls.'}, status=400)
    value = data.get('minutes', effective_options(owned_alarm.meeting)['snooze_minutes'])
    if isinstance(value, bool) or not str(value).isdigit() or not 1 <= int(value) <= 1440:
        return JsonResponse({'success': False, 'error': 'Snooze must be a whole number from 1 to 1440 minutes.'}, status=400)
    minutes = int(value)
    try:
        alarm = Alarm.objects.get(id=alarm_id, meeting__user=request.user)
        new_time = datetime.now() + timedelta(minutes=minutes)
        alarm.remind_at = _to_aware_dt(new_time)
        alarm.snoozed_at = timezone.now()
        alarm.automatic_snooze_count = 0
        alarm.triggered = False
        alarm.acknowledged_at = None
        alarm.push_sent_at = None
        alarm.desktop_alerted_at = None
        alarm.native_sent_at = None
        alarm.save()
        _notify_alarm_change(request.user.pk)
        return JsonResponse({'success': True, 'alarm_id': alarm_id, 'snoozed_to': iso_datetime(alarm.remind_at)})
    except Alarm.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Alarm not found'}, status=404)


@login_required
@require_POST
@transaction.atomic
def native_discovery_action_api(request):
    data = _get_request_json(request)
    notification_id = data.get('notification_id')
    action = data.get('action')
    if type(notification_id) is not int or action not in ('approve', 'dismiss'):
        return JsonResponse({'error': 'Invalid notification action.'}, status=400)
    update = get_object_or_404(MeetingNotification.objects.select_for_update(of=('self',)).filter(
        Q(meeting__user=request.user) | Q(message__user=request.user)), pk=notification_id)
    if update.message_id:
        if action != 'dismiss': return JsonResponse({'error': 'Review incomplete details in Cue first.'}, status=400)
        Message.objects.filter(pk=update.message_id, user=request.user).update(review_dismissed_at=timezone.now())
    else:
        meeting = Meeting.objects.select_for_update().get(pk=update.meeting_id)
        # A stale notification must never resurrect a dismissed/handled event.
        if meeting.status == 'confirmed' and update.kind == 'alarm_set' and action == 'dismiss':
            meeting.alarms.filter(triggered=False).update(triggered=True, acknowledged_at=timezone.now())
        elif meeting.status == 'pending':
            response = confirm_view(request, meeting.pk) if action == 'approve' else dismiss_view(request, meeting.pk)
            if response.status_code != 200: return response
    update.native_sent_at = update.web_sent_at = timezone.now()
    update.save(update_fields=['native_sent_at', 'web_sent_at'])
    _notify_alarm_change(request.user.pk)
    snapshot = json.loads(native_alarm_state_api(request).content)
    return JsonResponse({**snapshot, 'success': True})


@require_POST
@transaction.atomic
def native_alarm_action_api(request):
    """Replay a device action only against the alarm revision it observed."""
    data = _get_request_json(request)
    if not isinstance(data, dict):
        return JsonResponse({'error': 'Invalid device alarm action.'}, status=400)
    alarm_id, expected, target = data.get('alarm_id'), data.get('expected_at'), data.get('target_at')
    action = data.get('action')
    if (action not in ('snooze', 'dismiss', 'auto_snooze', 'missed', 'cancel_alarm') or
            any(isinstance(value, bool) or not isinstance(value, int) or value <= 0
                for value in (alarm_id, expected, target)) or
            max(expected, target) > 32503680000000):
        return JsonResponse({'error': 'Invalid device alarm action.'}, status=400)
    if action in ('snooze', 'auto_snooze') and (target <= expected or target > int((timezone.now() + timedelta(days=1)).timestamp() * 1000)):
        return JsonResponse({'error': 'Invalid snooze time.'}, status=400)
    alarm = Alarm.objects.select_for_update().filter(pk=alarm_id, meeting__user=request.user).first()
    if not alarm or alarm.meeting.status != 'confirmed':
        return JsonResponse({'success': True, 'applied': False})
    if alarm.kind != 'alarm' and action in ('snooze', 'auto_snooze'):
        return JsonResponse({'success': True, 'applied': False})
    current = int(alarm.remind_at.timestamp() * 1000)
    if alarm.triggered and action in ('snooze', 'auto_snooze'):
        return JsonResponse({'success': True, 'applied': False})
    if action in ('snooze', 'auto_snooze') and current == target:
        return JsonResponse({'success': True, 'applied': True})
    # A dismissal of this same alarm still wins when another device's snooze
    # reached the server first. An unrelated schedule edit has no snoozed_at
    # marker and keeps the ordinary revision check below.
    dismiss_after_snooze = (action == 'dismiss' and alarm.snoozed_at is not None
                            and expected < current and not alarm.triggered)
    if current != expected and not dismiss_after_snooze:
        return JsonResponse({'success': True, 'applied': False})
    if action == 'cancel_alarm':
        alarm.meeting.alarms.filter(triggered=False).update(triggered=True, acknowledged_at=timezone.now())
    elif action in ('dismiss', 'missed'):
        if alarm.triggered:
            return JsonResponse({'success': True, 'applied': True})
        if not alarm.triggered:
            alarm.triggered = True
            alarm.acknowledged_at = timezone.now() if action == 'dismiss' else None
            alarm.save(update_fields=['triggered', 'acknowledged_at'])
    else:
        if alarm.triggered:
            return JsonResponse({'success': True, 'applied': False})
        moment = datetime.fromtimestamp(target / 1000, tz=datetime_timezone.utc)
        if Alarm.objects.filter(meeting=alarm.meeting, remind_at=moment).exclude(pk=alarm.pk).exists():
            return JsonResponse({'success': True, 'applied': False})
        if action == 'auto_snooze' and alarm.automatic_snooze_count >= effective_options(alarm.meeting)['missed_alarm_retries']:
            return JsonResponse({'success': True, 'applied': False})
        alarm.remind_at = moment
        alarm.snoozed_at = timezone.now()
        alarm.automatic_snooze_count = alarm.automatic_snooze_count + 1 if action == 'auto_snooze' else 0
        alarm.acknowledged_at = None
        alarm.push_sent_at = None
        alarm.desktop_alerted_at = None
        alarm.native_sent_at = None
        alarm.save()
    _notify_alarm_change(request.user.pk)
    return JsonResponse({'success': True, 'applied': True})


def _active_notification_ids(user, now):
    from dashboard.discovery_notifications import with_actionability
    latest = MeetingNotification.objects.filter(
        Q(meeting__user=user) | Q(message__user=user)
    ).order_by('-id').values('pk')[:200]
    return list(with_actionability(MeetingNotification.objects.filter(pk__in=latest), now)
        .filter(_is_actionable=True).order_by('-id').values_list('pk', flat=True))


def _user_sync_version(user, cutoff=None, notification_ids=None):
    if cutoff is None:
        cutoff = timezone.now() - timedelta(minutes=2)
    import hashlib
    alarm_rows = list(Alarm.objects.filter(
        meeting__user=user, meeting__status='confirmed',
        triggered=False, remind_at__gte=cutoff
    ).order_by('remind_at').values_list('id', 'remind_at')[:60])
    alarms_sig = ','.join(f'{aid}:{int(rt.timestamp())}' for aid, rt in alarm_rows)

    notif_ids = (_active_notification_ids(user, datetime.now())
                 if notification_ids is None else notification_ids)
    notifs_sig = ','.join(str(nid) for nid in notif_ids)

    pref = UserPreference.objects.only('updated_at').filter(user=user).first()
    pref_sig = int(pref.updated_at.timestamp()) if pref and pref.updated_at else 0

    combined = f'{pref_sig}|{alarms_sig}|{notifs_sig}'
    return hashlib.sha1(combined.encode('utf-8')).hexdigest()[:16]


def native_sync_check_api(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Unauthorized'}, status=401)
    version = _user_sync_version(request.user)
    client_version = request.GET.get('v', '').strip()
    return JsonResponse({'changed': client_version != version, 'version': version})


def native_alarm_state_api(request):
    pref = _get_or_create_user_prefs(request.user)
    cutoff = timezone.now() - timedelta(minutes=2)
    Alarm.objects.filter(meeting__user=request.user, meeting__status='confirmed',
                         triggered=False, remind_at__lt=cutoff).update(triggered=True)
    rows = Alarm.objects.filter(meeting__user=request.user, meeting__status='confirmed',
                                triggered=False, remind_at__gte=cutoff).select_related('meeting', 'meeting__source_message').order_by('remind_at')[:60]
    from dashboard.discovery_notifications import content, meeting_excerpt, _short
    notification_ids = _active_notification_ids(request.user, datetime.now())
    # Only the twelve visible previews need message content; remaining IDs are
    # used for device reconciliation without downloading their bodies.
    active_updates = MeetingNotification.objects.filter(pk__in=notification_ids[:12]).select_related(
        'meeting', 'message', 'meeting__source_message').order_by('-id')
    def notice_preview(update):
        title, body, url = content(update)
        return {
            'id': update.pk,
            'title': title,
            'kind': update.kind,
            'body': body,
            'url': url,
            'source_caption': update.meeting.source_caption if update.meeting_id and update.meeting else '',
            'meeting_id': update.meeting_id or 0,
        }

    version = _user_sync_version(request.user, cutoff=cutoff, notification_ids=notification_ids)
    return JsonResponse({'owner': request.user.pk, 'version': version, 'preferences': effective_options(None,pref),
                         'active_notifications': notification_ids,
                         'notification_previews': [notice_preview(u) for u in active_updates], 'alarms': [
        {'id': a.pk, 'kind': a.kind, 'event_at': int(a.meeting.starts_at.timestamp()*1000), 'at': int(a.remind_at.timestamp()*1000), 'meeting': a.meeting_id,
         'title': a.meeting.display_title, 'source_caption': a.meeting.source_caption,
         'body': _short((f'{a.meeting.source_caption} · ' if a.meeting.source_caption else '') + a.meeting.starts_at_display + (f' · {a.meeting.location}' if a.meeting.location else '') + (f' · “{meeting_excerpt(a.meeting, 85)}”' if meeting_excerpt(a.meeting, 85) else ''), 280),
         'location': a.meeting.location or '',
         'details': _alarm_source_excerpt(a.meeting),
         'sound': effective_options(a.meeting, pref)['notification_sound' if a.kind == 'reminder' else 'alarm_sound'] if effective_options(a.meeting, pref)['sound_enabled'] else 'silent', 'snooze': effective_options(a.meeting, pref)['snooze_minutes'],
         'immersive': a.kind != 'reminder' and effective_options(a.meeting, pref)['immersive_alarm'],
         'repeat': a.kind != 'reminder' and effective_options(a.meeting, pref)['repeat_chime'], 'duration': effective_options(a.meeting,pref)['alarm_duration_seconds'], 'notification_duration': effective_options(a.meeting,pref)['notification_duration_seconds'], 'max_retries': effective_options(a.meeting,pref)['missed_alarm_retries'], 'vibrate': effective_options(a.meeting,pref)['vibration_enabled'], 'retries': a.automatic_snooze_count, 'status': a.status_label}
        for a in rows]})


def api_alarms_list(request):
    """Return all active and past alarms with meeting details."""
    user = request.user if request.user.is_authenticated else None
    user_filter = Q(user=user)
    pref = _get_or_create_user_prefs(user) if user else None
    reminder_mins = pref.reminder_minutes_before if pref else 15

    alarms = Alarm.objects.filter(meeting__in=Meeting.objects.filter(user_filter)).select_related('meeting', 'meeting__source_message').order_by('-id')
    data = []
    for a in alarms:
        m = a.meeting
        data.append({
            'id': a.id,
            'kind': a.kind,
            'event_at': int(m.starts_at.timestamp()*1000),
            'event_countdown': event_countdown(m.starts_at),
            'meeting_id': m.id if m else None,
            'title': m.display_title if m else 'Meeting Reminder',
            'source_caption': m.source_caption if m else '',
            'source_excerpt': _alarm_source_excerpt(m) if m else '',
            'starts_at': iso_datetime(m.starts_at) if m else '',
            'starts_at_display': m.starts_at_display if m else '',
            'location': (m.location or '') if m else '',
            'remind_at': iso_datetime(a.remind_at),
            'remind_at_display': a.remind_at_display,
            'triggered': bool(a.triggered),
            'alarm_status': a.status_label,
            'automatic_snooze_count': a.automatic_snooze_count,
            'alarm_options': effective_options(m, pref),
            'meeting_status': m.status if m else 'dismissed',
            'reminder_minutes': reminder_mins,
            'source': m.source if m else '',
            'channel': m.channel_display if m else 'Direct',
            'keyword_theme': m.keyword_theme if m else None
        })
    return JsonResponse({'alarms': data, 'count': len(data)})


@csrf_exempt
def api_alarm_toggle(request, alarm_id):
    """Toggle triggered/active status of an alarm."""
    alarm = get_object_or_404(Alarm, id=alarm_id, meeting__user=request.user)
    alarm.triggered = not alarm.triggered
    if not alarm.triggered:
        alarm.snoozed_at = None
        alarm.automatic_snooze_count = 0
        alarm.acknowledged_at = None
        alarm.push_sent_at = None
        alarm.desktop_alerted_at = None
        alarm.native_sent_at = None
    else:
        alarm.acknowledged_at = timezone.now()
    alarm.save()
    _notify_alarm_change(request.user.pk)
    return JsonResponse({
        'success': True,
        'alarm_id': alarm.id,
        'triggered': bool(alarm.triggered),
        'message': f"Alarm {'deactivated' if alarm.triggered else 'activated'}"
    })


def push_config_api(request):
    from django.middleware.csrf import get_token
    from dashboard.push_notifications import get_vapid_config
    _, public_key = get_vapid_config(create=True)
    return JsonResponse({
        'supported': bool(public_key),
        'public_key': public_key,
        'csrf_token': get_token(request),
        'subscription_count': PushSubscription.objects.filter(user=request.user, is_active=True).count(),
    })


def push_subscribe_api(request):
    data = _get_request_json(request)
    endpoint = data.get('endpoint')
    keys = data.get('keys') if isinstance(data.get('keys'), dict) else {}
    p256dh, auth = keys.get('p256dh'), keys.get('auth')
    if (not isinstance(endpoint, str) or not endpoint.startswith('https://') or len(endpoint) > 4096
            or not isinstance(p256dh, str) or not p256dh or len(p256dh) > 1024
            or not isinstance(auth, str) or not auth or len(auth) > 512):
        return JsonResponse({'success': False, 'error': 'Invalid browser push subscription.'}, status=400)
    subscription, _ = PushSubscription.objects.update_or_create(
        endpoint=endpoint,
        defaults={'user': request.user, 'p256dh': p256dh, 'auth': auth,
                  'is_active': True, 'failure_count': 0},
    )
    return JsonResponse({'success': True, 'subscription_id': subscription.pk})


def push_unsubscribe_api(request):
    endpoint = (_get_request_json(request) if request.content_type == 'application/json' else request.POST).get('endpoint')
    if isinstance(endpoint, str):
        PushSubscription.objects.filter(user=request.user, endpoint=endpoint).delete()
    return JsonResponse({'success': True})


def push_test_api(request):
    from dashboard.push_notifications import get_vapid_config, send_test_pushes
    if not get_vapid_config(create=True)[1]:
        return JsonResponse({'success': False, 'error': 'Push notifications are not configured on the server yet.'}, status=503)
    endpoint = (_get_request_json(request) if request.content_type == 'application/json' else request.POST).get('endpoint')
    if endpoint is not None and (not isinstance(endpoint, str) or not endpoint.startswith('https://')):
        return JsonResponse({'success': False, 'error': 'Invalid device endpoint.'}, status=400)
    sent = send_test_pushes(request.user, endpoint=endpoint)
    if not sent:
        return JsonResponse({'success': False, 'error': 'The push service did not accept the notification. Try disabling and enabling push on this device, then test again.'}, status=409)
    return JsonResponse({'success': True, 'sent_count': sent})


@csrf_exempt
def native_device_register_api(request):
    data = _get_request_json(request)
    platform, token = data.get('platform'), data.get('token')
    if platform not in ('ios', 'android') or not isinstance(token, str) or not 32 <= len(token) <= 512:
        return JsonResponse({'error': 'Invalid native device registration.'}, status=400)
    if platform == 'ios' and not re.fullmatch(r'[0-9a-fA-F]{64,}', token):
        return JsonResponse({'error': 'Invalid APNs device token.'}, status=400)
    if platform == 'android' and not re.fullmatch(r'[A-Za-z0-9_:\-]+', token):
        return JsonResponse({'error': 'Invalid FCM device token.'}, status=400)
    device, created = NativePushDevice.objects.get_or_create(
        token=token, defaults={'user': request.user, 'platform': platform},
    )
    if not created:
        if device.user_id != request.user.pk:
            device.scheduled_alarms = {}
            device.delivered_alarms = {}
        device.user = request.user
        device.platform = platform
        device.is_active = True
        device.save(update_fields=['user', 'platform', 'is_active', 'scheduled_alarms', 'delivered_alarms', 'updated_at'])
    return JsonResponse({'success': True, 'device_id': device.pk})


@csrf_exempt
def native_device_sync_api(request):
    data = _get_request_json(request)
    token, scheduled = data.get('token'), data.get('scheduled_alarms')
    if not isinstance(token, str) or not isinstance(scheduled, dict) or len(scheduled) > 60:
        return JsonResponse({'error': 'Invalid device alarm list.'}, status=400)
    device = NativePushDevice.objects.filter(user=request.user, token=token, is_active=True).first()
    if not device:
        return JsonResponse({'error': 'Device is not registered.'}, status=404)
    ids = [int(key) for key in scheduled if str(key).isdigit()]
    actual = Alarm.objects.filter(pk__in=ids, meeting__user=request.user, triggered=0).values_list('pk', 'remind_at')
    device.scheduled_alarms = {
        str(pk): iso_datetime(remind_at) for pk, remind_at in actual
        if _to_aware_dt(scheduled.get(str(pk))) == remind_at
    }
    device.save(update_fields=['scheduled_alarms', 'updated_at'])
    return JsonResponse({'success': True, 'scheduled_count': len(device.scheduled_alarms)})


@csrf_exempt
def native_device_unregister_api(request):
    token = _get_request_json(request).get('token')
    if isinstance(token, str):
        NativePushDevice.objects.filter(user=request.user, token=token).delete()
    return JsonResponse({'success': True})


# ============================================================
# MOBILE & SPA REST API ENDPOINTS
# ============================================================

def inbox_count_api(request):
    """Return pending meetings and separate review badges."""
    if not request.user.is_authenticated:
        return JsonResponse({
            'pending_count': 0, 'needs_review_count': 0,
        })
    review_qs = Message.objects.filter(
        user=request.user, extracted_meetings__isnull=True, meeting_evidence__isnull=True,
        review_dismissed_at__isnull=True,
    )
    return JsonResponse({
        'pending_count': Meeting.objects.filter(user=request.user, status='pending').count(),
        'needs_review_count': review_qs.count(),
    })


def dashboard_stats_api(request):
    """Return dashboard summary stats as JSON for web SPA and mobile app."""
    user = request.user if request.user.is_authenticated else None
    user_filter = Q(user=user)

    total_scanned = Message.objects.filter(user_filter).count()
    pending_cnt = Meeting.objects.filter(user_filter, status='pending').count()
    upcoming_cnt = Meeting.objects.filter(user_filter, status='confirmed').count()
    active_alarms_cnt = Alarm.objects.filter(meeting__in=Meeting.objects.filter(user_filter, status='confirmed'), triggered=False, remind_at__gte=timezone.now()).count()

    wa_info = _get_whatsapp_live_status(user.id if user else 1)
    email_cnt = EmailAccount.objects.filter(user=user, is_active=True).count() if user else EmailAccount.objects.filter(is_active=True).count()

    now = datetime.now()
    all_meetings = _schedule_state(Meeting.objects.filter(
        user_filter, status__in=['pending', 'confirmed']
    )).filter(schedule_completed=0).filter(Q(starts_at__gt=timezone.now()) | Q(latest_snoozed__isnull=False)).filter(Q(latest_remind__gt=timezone.now()) | Q(latest_remind__isnull=True) | Q(latest_snoozed__isnull=False)).prefetch_related('alarms').annotate(
        next_time=Case(When(latest_snoozed__isnull=False, then=F('latest_remind')),
                       default=F('starts_at'), output_field=DateTimeField())
    ).annotate(snooze_priority=Case(When(latest_snoozed__isnull=False, then=Value(0)),
                                  default=Value(1), output_field=IntegerField())
    ).order_by('snooze_priority', '-latest_snoozed', 'next_time', 'id')[:8]

    today_timeline = []
    cat_meetings = 0
    cat_classes = 0
    cat_interviews = 0
    cat_others = 0

    for m in all_meetings:
        time_str = "TBD"
        countdown_badge = None
        category = "Meeting"
        
        try:
            m_time = m.starts_at_dt
            if m_time:
                time_str = m_time.strftime('%I:%M %p')
                diff = m_time - now
                mins = int(diff.total_seconds() / 60)
                if mins > 0:
                    if mins < 60:
                        countdown_badge = f"In {mins} min"
                    else:
                        hrs = mins // 60
                        rem_mins = mins % 60
                        countdown_badge = f"In {hrs}h {rem_mins}m" if rem_mins else f"In {hrs}h"
                else:
                    # Meeting has reached or passed its start time
                    end_time = m.ends_at_dt
                    if end_time:
                        if now <= end_time:
                            countdown_badge = "Started"
                        else:
                            countdown_badge = "Ended"
                    else:
                        # If no explicit end time is recorded, display "Started" for 60 minutes, then "Ended"
                        if mins >= -60:
                            countdown_badge = "Started"
                        else:
                            countdown_badge = "Ended"
        except Exception:
            pass

        title_lower = m.title.lower()
        if "interview" in title_lower:
            category = "Interview"
            cat_interviews += 1
        elif "lecture" in title_lower or "class" in title_lower:
            category = "Class"
            cat_classes += 1
        elif "sync" in title_lower or "standup" in title_lower or "meeting" in title_lower:
            category = "Meeting"
            cat_meetings += 1
        else:
            cat_others += 1

        alarm = _display_alarm(m)
        alarm_status = alarm.status_label if alarm else 'inactive'
        if alarm_status in ('snoozed', 'ringing', 'dismissed', 'missed'):
            countdown_badge = alarm_status.capitalize()
        if alarm_status == 'snoozed':
            time_str = alarm.remind_at_dt.strftime('%I:%M %p')
        is_ended = (countdown_badge == "Ended")
        if len(today_timeline) < 8:
            today_timeline.append({
                'id': m.id,
                'title': m.display_title,
                'time_str': time_str,
                'starts_at': iso_datetime(m.starts_at),
                'starts_at_display': m.starts_at_display,
                'location': m.location or '',
                'category': category,
                'countdown_badge': countdown_badge,
                'alarm_status': alarm_status,
                'remind_at': iso_datetime(alarm.remind_at) if alarm else None,
                'status': 'ended' if is_ended else m.status,
                'is_ended': is_ended,
                'sender': m.sender_display,
                'group': m.group_display,
                'channel': m.channel_display,
                'keyword_theme': m.keyword_theme
            })

    # Keep active and future events at the top of "Next up". Python's stable
    # sort preserves chronological order within each group while moving ended
    # items below everything the user can still act on.
    today_timeline.sort(key=lambda item: item['is_ended'])

    total_chart = max(total_scanned, pending_cnt + upcoming_cnt, 1)
    if total_scanned > (cat_meetings + cat_classes + cat_interviews + cat_others):
        cat_others += (total_scanned - (cat_meetings + cat_classes + cat_interviews + cat_others))
    
    pct_meetings = int((cat_meetings / total_chart) * 100) if total_chart else 0
    pct_classes = int((cat_classes / total_chart) * 100) if total_chart else 0
    pct_interviews = int((cat_interviews / total_chart) * 100) if total_chart else 0
    pct_others = max(0, 100 - (pct_meetings + pct_classes + pct_interviews))

    recent_detections = []
    for m in Meeting.objects.filter(user_filter).order_by('-id')[:6]:
        source_label = "WhatsApp" if "whatsapp" in m.source.lower() else "Email" if "email" in m.source.lower() else "Direct Ingest"
        is_m_ended = False
        try:
            m_time = m.starts_at_dt
            if m_time:
                end_time = m.ends_at_dt
                if end_time:
                    is_m_ended = now > end_time
                else:
                    is_m_ended = (now - m_time).total_seconds() > 3600
        except Exception:
            pass

        recent_detections.append({
            'id': m.id,
            'title': m.display_title,
            'keyword_display': m.keyword_display,
            'keyword_theme': m.keyword_theme,
            'sender_display': m.sender_display,
            'group_display': m.group_display,
            'source': m.source,
            'source_label': source_label,
            'starts_at_display': m.starts_at_display,
            'status': 'ended' if is_m_ended else m.status,
            'is_ended': is_m_ended,
            'location': m.location or '',
            'review_label': _meeting_review_label(m),
        })

    needs_review_qs = Message.objects.filter(
        user_filter, extracted_meetings__isnull=True, meeting_evidence__isnull=True,
        review_dismissed_at__isnull=True,
    ).distinct().order_by('-id')
    needs_review_messages = [{
        'id': msg.id,
        'sender': msg.sender or 'Unknown sender',
        'channel': msg.channel_display,
        'body': msg.body[:180],
        'received_at_relative': msg.received_at_relative,
    } for msg in needs_review_qs[:4]]

    recent_activity = []
    for m in Message.objects.filter(user_filter).order_by('-id')[:5]:
        source_label = "WhatsApp" if "whatsapp" in m.source.lower() else "Email" if "email" in m.source.lower() else "Direct"
        recent_activity.append({
            'id': m.id,
            'text': f"From {m.sender or 'Contact'}: {m.body[:50]}",
            'source': source_label,
            'time': m.received_at_relative,
            'exact_time': m.received_at_display,
            'is_alarm': False,
        })

    for a in Alarm.objects.filter(meeting__in=Meeting.objects.filter(user_filter)).order_by('-id')[:3]:
        time_display = "Scheduled"
        try:
            a_time = a.remind_at_dt
            if a_time:
                time_display = a_time.strftime('%I:%M %p')
        except Exception:
            pass
        recent_activity.insert(0, {
            'id': f"alarm-{a.id}",
            'text': f"Alarm set for {a.meeting.title if a.meeting else 'Meeting'}",
            'source': "Alarm",
            'time': time_display,
            'exact_time': a.remind_at_display if hasattr(a, 'remind_at_display') else time_display,
            'is_alarm': True,
        })

    name = (user.get_full_name() or user.username) if user else "Cue User"
    initials = "".join([part[0].upper() for part in name.split()[:2]]) if name else "CU"
    accuracy_data = _calculate_regex_accuracy(user_filter)

    return JsonResponse({
        'total_scanned': total_scanned,
        'pending_count': pending_cnt,
        'upcoming_count': upcoming_cnt,
        'active_alarms_count': active_alarms_cnt,
        'active_events_count': Alarm.objects.filter(meeting__user=user, meeting__status='confirmed', triggered=False, remind_at__gte=timezone.now()).values('meeting_id').distinct().count(),
        'needs_review_count': needs_review_qs.count(),
        'needs_review_messages': needs_review_messages,
        'email_connected': email_cnt > 0,
        'whatsapp': wa_info,
        'accuracy': accuracy_data,
        'today_timeline': today_timeline,
        'recent_detections': recent_detections,
        'recent_activity': recent_activity[:6],
        'categories': {
            'meetings': cat_meetings,
            'classes': cat_classes,
            'interviews': cat_interviews,
            'others': cat_others,
            'pct_meetings': pct_meetings,
            'pct_classes': pct_classes,
            'pct_interviews': pct_interviews,
            'pct_others': pct_others,
        },
        'user': {
            'display_name': name,
            'email': user.email if user else 'user@cue.app',
            'initials': initials
        }
    })


def inbox_list_api(request):
    """Return pending meetings list formatted for mobile and web clients."""
    user = request.user if request.user.is_authenticated else None
    user_filter = Q(user=user)
    queryset = Meeting.objects.filter(user_filter, status='pending').order_by('-id')
    if request.GET.get('meeting_id', '').isdigit():
        queryset = queryset.filter(pk=int(request.GET['meeting_id']))
    total = queryset.count()
    try:
        before = int(request.GET.get('before', 0))
    except (TypeError, ValueError):
        before = 0
    if before > 0:
        queryset = queryset.filter(id__lt=before)
    available = queryset.count()
    try:
        offset = max(0, int(request.GET.get('offset', 0)))
    except (TypeError, ValueError):
        offset = 0
    meetings = queryset[offset:offset + 50]

    data = []
    for m in meetings:
        body_text = m.source_message.body if m.source_message else (m.original_message or '')
        data.append({
            'id': m.id,
            'title': m.display_title,
            'starts_at': iso_datetime(m.starts_at),
            'starts_at_display': m.starts_at_display,
            'location': m.location or '',
            'source': m.source,
            'sender': m.sender_display,
            'group': m.group_display,
            'channel': m.channel_display,
            'keyword': m.keyword_display,
            'keyword_theme': m.keyword_theme,
            'body_snippet': body_text[:140] if body_text else '',
            'original_message': body_text,
            'capture_status': m.source_message.capture_status if m.source_message else 'unverified',
            'scanned_at_relative': m.scanned_at_relative,
            'sent_at_time_only': m.sent_at_time_only,
            'sent_at_exact': m.sent_at_exact,
            'received_at': iso_datetime(m.received_at),
            'received_at_display': m.received_at_display,
            'is_edited': bool(m.is_edited),
            'original_title': m.original_title or '',
            'original_starts_at': iso_datetime(m.original_starts_at) or '',
            'original_starts_at_display': m.original_starts_at_display,
            'original_location': m.original_location or '',
            'is_expired': bool(m.is_expired),
            'status': m.status,
            **_meeting_match_data(m),
        })
    return JsonResponse({'meetings': data, 'count': total, 'has_more': offset + len(data) < available})


def upcoming_list_api(request):
    """Return confirmed upcoming meetings list with alarm and message details as JSON."""
    user = request.user if request.user.is_authenticated else None
    user_filter = Q(user=user)
    pref = _get_or_create_user_prefs(user) if user else None
    default_lead = pref.reminder_minutes_before if pref else 15

    queryset = _schedule_state(Meeting.objects.filter(user_filter, status='confirmed')).prefetch_related('alarms').order_by('starts_at', 'id')
    section = request.GET.get('section')
    if section in ('active', 'completed') and 'meeting_id' not in request.GET:
        queryset = queryset.filter(schedule_completed=1 if section == 'completed' else 0)
    if 'meeting_id' in request.GET:
        try:
            queryset = queryset.filter(pk=int(request.GET['meeting_id']))
        except (TypeError, ValueError):
            queryset = queryset.none()
    if section == 'completed':
        queryset = queryset.order_by('-starts_at', '-id')
    total = queryset.count()
    after_start = request.GET.get('after_start')
    try:
        after_id = int(request.GET.get('after_id', 0))
    except (TypeError, ValueError):
        after_id = 0
    if after_start and after_id > 0:
        if section == 'completed':
            queryset = queryset.filter(Q(starts_at__lt=after_start) | Q(starts_at=after_start, id__lt=after_id))
        else:
            queryset = queryset.filter(Q(starts_at__gt=after_start) | Q(starts_at=after_start, id__gt=after_id))
    available = queryset.count()
    try:
        offset = max(0, int(request.GET.get('offset', 0)))
    except (TypeError, ValueError):
        offset = 0
    meetings = queryset[offset:offset + 50]

    data = []
    for m in meetings:
        body_text = m.source_message.body if m.source_message else (m.original_message or '')
        alarm = _display_alarm(m)

        alarm_active = True
        alarm_id = None
        remind_at = None
        remind_at_display = ''
        lead_mins = m.reminder_lead_minutes if m.reminder_lead_minutes is not None else default_lead

        if alarm:
            alarm_id = alarm.id
            alarm_active = not bool(alarm.triggered)
            remind_at = alarm.remind_at
            remind_at_display = alarm.remind_at_display


        data.append({
            'id': m.id,
            'meeting_id': m.id,
            'title': m.display_title,
            'starts_at': iso_datetime(m.starts_at),
            'starts_at_display': m.starts_at_display,
            'location': m.location or '',
            'source': m.source,
            'sender': m.sender_display,
            'group': m.group_display,
            'channel': m.channel_display,
            'keyword': m.keyword_display,
            'keyword_theme': m.keyword_theme,
            'status': m.status,
            'original_message': body_text,
            'capture_status': m.source_message.capture_status if m.source_message else 'unverified',
            'body_snippet': body_text[:140] if body_text else '',
            'scanned_at_relative': m.scanned_at_relative,
            'sent_at_time_only': m.sent_at_time_only,
            'sent_at_exact': m.sent_at_exact,
            'received_at': iso_datetime(m.received_at),
            'received_at_display': m.received_at_display,
            'is_edited': bool(m.is_edited),
            'original_title': m.original_title or '',
            'original_starts_at': iso_datetime(m.original_starts_at) or '',
            'original_starts_at_display': m.original_starts_at_display,
            'original_location': m.original_location or '',
            'is_expired': bool(m.is_expired),
            'alarm_id': alarm_id,
            'alarm_active': alarm_active,
            'is_completed': bool(m.schedule_completed),
            'alarm_options': m.alarm_options,
            'effective_alarm_options': effective_options(m, pref),
            'alarm_status': alarm.status_label if alarm else 'inactive',
            'remind_at': iso_datetime(remind_at),
            'remind_at_display': remind_at_display,
            'reminder_minutes': lead_mins,
            'reminder_uses_default': m.reminder_lead_minutes is None,
            'reminder_interval_display': format_reminder_interval(lead_mins),
            'reminder_tier': m.reminder_tier or 'standard',
            'reminder_tier_display': m.reminder_tier_display,
            'reminder_schedule_summary': m.reminder_schedule_summary,
            'custom_advance_interval': m.custom_advance_interval or 'weekly',
            'custom_same_day_interval': m.custom_same_day_interval or '2_hours',
            **_meeting_match_data(m),
        })
    return JsonResponse({'meetings': data, 'count': total, 'has_more': offset + len(data) < available})


@csrf_exempt
@transaction.atomic
def api_meeting_edit(request, meeting_id):
    """Edit meeting title, date/time, location, reminder tier, and custom schedule."""
    user = request.user if request.user.is_authenticated else None
    user_filter = Q(user=user)
    meeting = get_object_or_404(Meeting.objects.filter(user_filter), id=meeting_id)

    data = _get_request_json(request)
    title = data.get('title')
    starts_at = data.get('starts_at')
    location = data.get('location')
    reminder_mins = data.get('reminder_minutes')
    if 'use_default_lead' in data and type(data['use_default_lead']) is not bool:
        return JsonResponse({'error':'Invalid advance alert preference.'},status=400)
    reset_lead = data.get('use_default_lead') is True and meeting.reminder_lead_minutes is not None
    if data.get('use_default_lead') is True: reminder_mins = None
    reminder_tier = data.get('reminder_tier')
    custom_advance = data.get('custom_advance_interval')
    custom_same_day = data.get('custom_same_day_interval')

    if 'alarm_options' in data:
        try:
            meeting.alarm_options = validate_options(data['alarm_options'], request.user)
        except ValueError as error:
            return JsonResponse({'error': str(error)}, status=400)

    # Past time validation: prevent setting past alarms
    if isinstance(starts_at, str) and starts_at.strip():
        dt_val = _to_naive_dt(starts_at.strip())
        if dt_val and _to_aware_dt(starts_at) != meeting.starts_at and dt_val < datetime.now() - timedelta(minutes=1):
            return JsonResponse({'success': False, 'error': 'Cannot set meeting or alarm time in the past.'}, status=400)

    if starts_at is not None and (not isinstance(starts_at, str) or not _to_naive_dt(starts_at)):
        return JsonResponse({'success': False, 'error': 'Enter a valid event date and time.'}, status=400)
    if reminder_mins is not None and (isinstance(reminder_mins, bool) or not str(reminder_mins).isdigit() or int(reminder_mins) > 30):
        return JsonResponse({'success': False, 'error': 'Choose an advance alert from Off to 30 minutes.'}, status=400)

    choices = {'reminder_tier': ('standard', 'gentle', 'intensive', 'custom'),
               'custom_advance_interval': ('daily', '2_days', 'weekly', '2_weeks', 'monthly'),
               'custom_same_day_interval': ('none', '1_hour', '2_hours', '5_hours')}
    for field, allowed in choices.items():
        if field in data and data[field] not in allowed:
            return JsonResponse({'error': 'Invalid reminder cadence.'}, status=400)
    cadence_changed = any(field in data and data[field] != getattr(meeting, field) for field in choices)
    if reset_lead:
        meeting.reminder_lead_minutes = None
    elif reminder_mins is not None:
        meeting.reminder_lead_minutes = int(reminder_mins)
    original_start = meeting.starts_at
    normalized_start = _to_aware_dt(starts_at) if isinstance(starts_at, str) and starts_at.strip() else None
    changed = (
        (isinstance(title, str) and title.strip() and title.strip() != meeting.title)
        or (location is not None and location.strip() != (meeting.location or ''))
        or (normalized_start is not None and normalized_start != meeting.starts_at)
    )

    # Save original values before the first actual extraction correction.
    if changed and not meeting.is_edited:
        meeting.original_title = meeting.title
        meeting.original_starts_at = meeting.starts_at
        meeting.original_location = meeting.location or ""
        meeting.is_edited = True
    if changed and meeting.match_status != 'manual':
        meeting.review_outcome = 'corrected'

    if title is not None and title.strip():
        meeting.title = title.strip()

    if location is not None:
        meeting.location = location.strip()

    if isinstance(starts_at, str) and starts_at.strip():
        meeting.starts_at = normalized_start

    if reminder_tier:
        meeting.reminder_tier = reminder_tier
    if custom_advance is not None:
        meeting.custom_advance_interval = custom_advance
    if custom_same_day is not None:
        meeting.custom_same_day_interval = custom_same_day

    meeting.save()

    # Update or recalculate alarm
    pref = _get_or_create_user_prefs(user) if user else None
    lead = int(reminder_mins) if reminder_mins is not None else (pref.reminder_minutes_before if pref else 15)

    from dashboard.services import schedule_reminder
    if (normalized_start is not None and normalized_start != original_start) or reminder_mins is not None or reset_lead or cadence_changed:
        schedule_reminder(meeting, lead, replace=True)
    _notify_alarm_change(request.user.pk)

    return JsonResponse({
        'success': True,
        'meeting_id': meeting.id,
        'title': meeting.display_title,
        'starts_at': iso_datetime(meeting.starts_at),
        'starts_at_display': meeting.starts_at_display,
        'location': meeting.location,
        'is_edited': bool(meeting.is_edited),
        'original_title': meeting.original_title or '',
        'original_starts_at_display': meeting.original_starts_at_display,
        'original_location': meeting.original_location or '',
        'reminder_minutes': lead,
        'reminder_interval_display': format_reminder_interval(lead),
        'reminder_tier': meeting.reminder_tier,
        'reminder_tier_display': meeting.reminder_tier_display,
        'reminder_schedule_summary': meeting.reminder_schedule_summary,
        'custom_advance_interval': meeting.custom_advance_interval,
        'custom_same_day_interval': meeting.custom_same_day_interval,
        'message': f'Meeting "{meeting.title}" updated successfully!'
    })


@csrf_exempt
def api_meeting_delete(request, meeting_id):
    """Delete a meeting and its linked alarms from schedule."""
    user = request.user if request.user.is_authenticated else None
    user_filter = Q(user=user)
    meeting = get_object_or_404(Meeting.objects.filter(user_filter), id=meeting_id)
    title = meeting.title
    meeting.delete()
    return JsonResponse({
        'success': True,
        'meeting_id': meeting_id,
        'message': f'Meeting "{title}" removed from schedule.'
    })



def history_list_api(request):
    """Return message stream log as JSON."""
    user = request.user if request.user.is_authenticated else None
    user_filter = Q(user=user)
    messages_qs = Message.objects.filter(user_filter)
    if request.GET.get('filter') == 'review':
        messages_qs = messages_qs.filter(
            extracted_meetings__isnull=True, meeting_evidence__isnull=True,
            review_dismissed_at__isnull=True,
        )
    if request.GET.get('message_id', '').isdigit():
        messages_qs = messages_qs.filter(pk=int(request.GET['message_id']))
    messages_qs = messages_qs.distinct().order_by('-id')
    total = messages_qs.count()
    try:
        before = int(request.GET.get('before', 0))
    except (TypeError, ValueError):
        before = 0
    if before > 0:
        messages_qs = messages_qs.filter(id__lt=before)
    available = messages_qs.count()
    try:
        offset = max(0, int(request.GET.get('offset', 0)))
    except (TypeError, ValueError):
        offset = 0
    messages = messages_qs.prefetch_related('extracted_meetings', 'meeting_evidence__meeting')[offset:offset + 50]
    review_prefs = None
    if request.GET.get('filter') == 'review' and user:
        from cue.extractor.preferences import UserPreferences
        pref = _get_or_create_user_prefs(user)
        review_prefs = UserPreferences(pref.get_trigger_list(), pref.get_ignore_list(),
                                       pref.auto_alarm, pref.reminder_minutes_before)

    data = []
    for msg in messages:
        extracted = []
        linked_meetings = {mtg.id: mtg for mtg in msg.extracted_meetings.all()}
        for evidence in msg.meeting_evidence.all():
            linked_meetings[evidence.meeting_id] = evidence.meeting
        for mtg in linked_meetings.values():
            extracted.append({
                'id': mtg.id,
                'title': mtg.title,
                'starts_at_display': mtg.starts_at_display,
                'event_status_display': mtg.event_status_display,
                'keyword_display': mtg.keyword_display,
                'keyword_theme': mtg.keyword_theme,
                'status': mtg.status
            })

        review_details = msg.review_details or {}
        if review_details.get('version') != 5 and not extracted and review_prefs:
            from cue.extractor.meeting_parser import explain_review
            review_details = explain_review(
                '\n'.join(part for part in [msg.subject, msg.body] if part),
                review_prefs, reference_time=msg.received_at_dt,
            )
            review_details['basis'] = 'current_rules'
        data.append({
            'id': msg.id,
            'sender': msg.sender or 'Contact',
            'group_name': msg.group_name,
            'is_group': msg.is_group,
            'source': msg.source,
            'channel': msg.channel_display,
            'body': msg.body,
            'capture_status': msg.capture_status,
            'capture_source': msg.capture_source,
            'capture_checked_at': msg.capture_checked_at.isoformat() if msg.capture_checked_at else None,
            'received_at': iso_datetime(msg.received_at),
            'received_at_display': msg.received_at_display,
            'received_at_time_only': msg.received_at_time_only,
            'received_at_relative': msg.received_at_relative,
            'has_meeting': len(extracted) > 0,
            'extracted_meetings': extracted,
            'review_details': review_details if not extracted else {},
        })
    return JsonResponse({'messages': data, 'count': total, 'has_more': offset + len(data) < available})


@csrf_exempt
@require_POST
def api_dismiss_review_message(request, message_id):
    """Remove an unclassified message from the review queue, retaining its scan log."""
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Sign in to review messages.'}, status=401)
    if request.headers.get('X-Requested-With') != 'XMLHttpRequest':
        return JsonResponse({'error': 'Send a request from Cue.'}, status=400)
    message = get_object_or_404(Message, id=message_id, user=request.user)
    if message.extracted_meetings.exists() or message.meeting_evidence.exists():
        return JsonResponse({'error': 'This message already has a meeting.'}, status=409)
    if message.review_dismissed_at is None:
        message.review_dismissed_at = timezone.now()
        message.save(update_fields=['review_dismissed_at'])
        _notify_alarm_change(request.user.pk)
    return JsonResponse({'success': True, 'message_id': message_id})


@csrf_exempt
@transaction.atomic
def api_history_approve_meeting(request, message_id):
    """Turn one saved review message into a pending, user-checked meeting."""
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Sign in to review messages.'}, status=401)
    if request.method not in ('GET', 'POST'):
        return JsonResponse({'error': 'Method not allowed.'}, status=405)
    if request.method == 'POST' and (
        request.headers.get('X-Requested-With') != 'XMLHttpRequest'
        or request.content_type != 'application/json'
    ):
        return JsonResponse({'error': 'Send a JSON request from Cue.'}, status=400)

    message = get_object_or_404(
        Message.objects.select_for_update(), id=message_id, user=request.user,
    )
    existing = message.extracted_meetings.order_by('id').first()
    if not existing:
        linked_evidence = message.meeting_evidence.select_related('meeting').order_by('id').first()
        existing = linked_evidence.meeting if linked_evidence else None
    if existing:
        return JsonResponse({
            'error': 'This message already has a meeting.', 'meeting_id': existing.id,
        }, status=409)

    full_text = '\n'.join(part for part in (message.subject, message.body) if part)
    if request.method == 'GET':
        from cue.extractor.date_parser import parse_datetime_range
        from cue.extractor.meeting_parser import extract_location, suggest_review_title
        from dashboard.services import local_now
        pref = _get_or_create_user_prefs(request.user)
        prefs = _to_user_preferences_obj(pref)
        try:
            start, _ = parse_datetime_range(
                full_text, reference_time=message.received_at_dt or local_now(),
            )
        except (ValueError, OverflowError):
            start = None
        return JsonResponse({
            'title': suggest_review_title(full_text, prefs),
            'starts_at': start.strftime('%Y-%m-%dT%H:%M') if start else '',
            'location': extract_location(full_text) or '',
        })

    data = _get_request_json(request)
    if not isinstance(data, dict):
        return JsonResponse({'error': 'Enter valid meeting details.'}, status=400)
    title = data.get('title')
    starts_at = data.get('starts_at')
    location = data.get('location', '')
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 500:
        return JsonResponse({'error': 'Enter a meeting title (up to 500 characters).'}, status=400)
    if not isinstance(starts_at, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}', starts_at):
        return JsonResponse({'error': 'Enter a valid meeting date and time.'}, status=400)
    start = _to_naive_dt(starts_at)
    if start is None:
        return JsonResponse({'error': 'Enter a valid meeting date and time.'}, status=400)
    from dashboard.services import local_now, queue_meeting_notification
    now = local_now()
    if start <= now:
        return JsonResponse({'error': 'Choose a future meeting time.'}, status=400)
    if not isinstance(location, str) or len(location.strip()) > 300:
        return JsonResponse({'error': 'Location must be 300 characters or fewer.'}, status=400)

    pref = _get_or_create_user_prefs(request.user)
    meeting = Meeting.objects.create(
        user=request.user, title=title.strip(), starts_at=_to_aware_dt(start),
        location=location.strip(), source=message.source,
        original_message=full_text, status='pending', source_message=message,
        created_at=_to_aware_dt(now), match_status='manual',
        reminder_tier=pref.default_reminder_tier,
        custom_advance_interval=pref.default_custom_advance,
        custom_same_day_interval=pref.default_custom_same_day,
    )
    MeetingEvidence.objects.create(
        meeting=meeting, message=message, decision='manual',
        extracted_title=meeting.title, extracted_starts_at=meeting.starts_at,
        extracted_location=meeting.location or '',
    )
    queue_meeting_notification(meeting)
    _notify_alarm_change(request.user.pk)
    return JsonResponse({
        'success': True, 'meeting_id': meeting.id, 'status': meeting.status,
        'message': 'Meeting saved to Inbox for confirmation.',
    }, status=201)


@csrf_exempt
@transaction.atomic
def api_rules_view(request):
    """REST API endpoint to get and update detection rules & keywords."""
    user = request.user if (request.user and request.user.is_authenticated) else User.objects.first()
    pref = _get_or_create_user_prefs(user)

    if request.method == 'POST':
        data = _get_request_json(request)
        trigger_raw = data.get('trigger_keywords', '').strip()
        ignore_raw = data.get('ignore_keywords', '').strip()
        old_lead = pref.reminder_minutes_before
        reminder = data.get('reminder_minutes', data.get('reminder_minutes_before', pref.reminder_minutes_before))
        if isinstance(reminder,bool) or not str(reminder).isdigit() or int(reminder)>30:
            return JsonResponse({'error':'Choose an advance alert from Off to 30 minutes.'},status=400)
        reminder=int(reminder)
        default_tier = data.get('default_reminder_tier') or data.get('reminder_tier')
        default_advance = data.get('default_custom_advance') or data.get('custom_advance_interval')
        default_same_day = data.get('default_custom_same_day') or data.get('custom_same_day_interval')
        auto_alarm = data.get('auto_alarm', pref.auto_alarm) in ['on', 'true', True]
        sound_enabled = data.get('sound_enabled', pref.sound_enabled) in ['on', 'true', True]
        from dashboard.discovery_notifications import REPEAT_CHOICES
        notice_repeat = data.get('notice_repeat', pref.notice_repeat if pref else 'auto')
        if notice_repeat not in REPEAT_CHOICES:
            return JsonResponse({'error': 'Choose a valid notice repeat interval.'}, status=400)
        notification_sound = data.get('notification_sound', pref.notification_sound if pref else 'cue')

        alarm_sound = data.get('alarm_sound', pref.alarm_sound if pref else 'morning')
        snooze_minutes = data.get('snooze_minutes', pref.snooze_minutes if pref else 5)
        repeat_chime = data.get('repeat_chime', pref.repeat_chime if pref else True)
        immersive_alarm = data.get('immersive_alarm', pref.immersive_alarm if pref else True)
        from dashboard.alarm_options import DEFAULTS
        try:
            validate_options({key:value for key,value in data.items() if key in DEFAULTS}, request.user)
        except ValueError as error:
            return JsonResponse({'error': str(error)}, status=400)
        if isinstance(snooze_minutes, bool) or not str(snooze_minutes).isdigit() or not 1 <= int(snooze_minutes) <= 1440:
            return JsonResponse({'success': False, 'error': 'Choose a valid snooze duration.'}, status=400)
        if not isinstance(repeat_chime, bool) or not isinstance(immersive_alarm, bool):
            return JsonResponse({'success': False, 'error': 'Invalid alarm display preference.'}, status=400)

        if pref:
            if 'trigger_keywords' in data:
                pref.trigger_keywords = trigger_raw
            if 'ignore_keywords' in data:
                pref.ignore_keywords = ignore_raw
            if default_tier:
                pref.default_reminder_tier = default_tier
            if default_advance is not None:
                pref.default_custom_advance = default_advance
            if default_same_day is not None:
                pref.default_custom_same_day = default_same_day
            try:
                pref.reminder_minutes_before = int(reminder)
            except ValueError:
                pref.reminder_minutes_before = 15
            pref.auto_alarm = auto_alarm
            pref.sound_enabled = sound_enabled
            pref.delivery_options = {**pref.delivery_options, **{key:data[key] for key in ('notification_duration_seconds','alarm_duration_seconds','missed_alarm_retries','vibration_enabled') if key in data}}
            pref.notice_repeat = notice_repeat
            pref.notification_sound = notification_sound
            pref.alarm_sound = alarm_sound
            pref.snooze_minutes = int(snooze_minutes)
            pref.repeat_chime = repeat_chime
            pref.immersive_alarm = immersive_alarm
            if 'trigger_keywords' in data or 'ignore_keywords' in data:
                pref.rules_reviewed = True
            pref.save()
            if old_lead != pref.reminder_minutes_before:
                from dashboard.services import schedule_reminder
                for event in Meeting.objects.filter(user=user,status='confirmed',starts_at__gt=timezone.now(),reminder_lead_minutes__isnull=True,alarms__triggered=False).distinct():
                    schedule_reminder(event,pref.reminder_minutes_before,replace=True)
            _notify_alarm_change(user.pk)

        return JsonResponse({
            'success': True,
            'message': 'Rules and preferences saved!',
            'preferences': {
                'trigger_keywords': pref.trigger_keywords if pref else "",
                'ignore_keywords': pref.ignore_keywords if pref else "",
                'reminder_minutes_before': pref.reminder_minutes_before if pref else 15,
                'default_reminder_tier': pref.default_reminder_tier if pref else 'standard',
                'default_custom_advance': pref.default_custom_advance if pref else 'weekly',
                'default_custom_same_day': pref.default_custom_same_day if pref else '2_hours',
                'auto_alarm': pref.auto_alarm if pref else False,
                'sound_enabled': pref.sound_enabled if pref else True,
                'notification_sound': pref.notification_sound if pref else 'cue',
                'notice_repeat': pref.notice_repeat if pref else 'auto',
                'alarm_sound': pref.alarm_sound if pref else 'morning',
                'snooze_minutes': pref.snooze_minutes if pref else 5,
                'repeat_chime': pref.repeat_chime if pref else True,
                'immersive_alarm': pref.immersive_alarm if pref else True,
                **effective_options(None,pref),
            }
        })

    return JsonResponse({
        'trigger_keywords': pref.trigger_keywords if pref else "",
        'ignore_keywords': pref.ignore_keywords if pref else "",
        'reminder_minutes_before': pref.reminder_minutes_before if pref else 15,
        'default_reminder_tier': pref.default_reminder_tier if pref else 'standard',
        'default_custom_advance': pref.default_custom_advance if pref else 'weekly',
        'default_custom_same_day': pref.default_custom_same_day if pref else '2_hours',
        'auto_alarm': pref.auto_alarm if pref else False,
        'sound_enabled': pref.sound_enabled if pref else True,
        'notification_sound': pref.notification_sound if pref else 'cue',
                'notice_repeat': pref.notice_repeat if pref else 'auto',
        'alarm_sound': pref.alarm_sound if pref else 'morning',
        'snooze_minutes': pref.snooze_minutes if pref else 5,
        'repeat_chime': pref.repeat_chime if pref else True,
        'immersive_alarm': pref.immersive_alarm if pref else True,
                **effective_options(None,pref),
    })


@csrf_exempt
def api_meeting_update_location(request, meeting_id):
    """Update or specify physical or online location for a meeting."""
    user = request.user if request.user.is_authenticated else None
    user_filter = Q(user=user)
    meeting = get_object_or_404(Meeting.objects.filter(user_filter), id=meeting_id)
    data = _get_request_json(request)
    new_loc = data.get('location', '').strip()
    if new_loc != (meeting.location or ''):
        if not meeting.is_edited:
            meeting.original_title = meeting.title
            meeting.original_starts_at = meeting.starts_at
            meeting.original_location = meeting.location or ''
        meeting.is_edited = True
        meeting.review_outcome = 'corrected'
    meeting.location = new_loc
    meeting.save()
    return JsonResponse({
        'success': True,
        'meeting_id': meeting.id,
        'location': meeting.location,
        'message': f'Location updated to "{meeting.location}"' if meeting.location else 'Location removed'
    })


@csrf_exempt
def api_scan_text(request):
    return quick_scan_message_view(request)


def api_global_search(request):
    """Global search across confirmed meetings, pending inbox items, and scan logs."""
    q = request.GET.get('q', '').strip()
    if not q:
        return JsonResponse({
            'query': '',
            'total_count': 0,
            'meetings': [],
            'inbox': [],
            'logs': []
        })

    user = request.user if (request.user and request.user.is_authenticated) else None
    user_filter = Q(user=user)

    q_lower = q.lower()

    # 1. Search Meetings (Confirmed & Upcoming)
    meetings_sql = list(Meeting.objects.filter(user_filter, status='confirmed').filter(
        Q(title__icontains=q) |
        Q(location__icontains=q) |
        Q(source_message__sender__icontains=q)
    ).order_by('-id')[:10])

    seen_meeting_ids = {m.id for m in meetings_sql}
    if len(meetings_sql) < 10:
        candidates = Meeting.objects.filter(user_filter, status='confirmed').exclude(id__in=seen_meeting_ids).order_by('-id')[:30]
        for m in candidates:
            if q_lower in (m.original_message or '').lower():
                meetings_sql.append(m)
                if len(meetings_sql) >= 10:
                    break

    meetings_data = []
    for m in meetings_sql:
        alarm = _display_alarm(m)
        meetings_data.append({
            'id': m.id,
            'title': m.display_title,
            'starts_at': iso_datetime(m.starts_at),
            'starts_at_display': m.starts_at_display,
            'location': m.location or '',
            'source': m.source,
            'channel': m.channel_display,
            'sender': m.sender,
            'group': m.group,
            'status': m.status,
            'alarm_active': bool(alarm and alarm.triggered == 0) if alarm else False,
            'alarm_status': alarm.status_label if alarm else 'inactive',
            'reminder_tier_display': m.reminder_tier_display,
        })

    # 2. Search Inbox (Pending items)
    inbox_sql = list(Meeting.objects.filter(user_filter, status='pending').filter(
        Q(title__icontains=q) |
        Q(location__icontains=q) |
        Q(source_message__sender__icontains=q)
    ).order_by('-id')[:10])

    seen_inbox_ids = {m.id for m in inbox_sql}
    if len(inbox_sql) < 10:
        candidates = Meeting.objects.filter(user_filter, status='pending').exclude(id__in=seen_inbox_ids).order_by('-id')[:30]
        for m in candidates:
            if q_lower in (m.original_message or '').lower():
                inbox_sql.append(m)
                if len(inbox_sql) >= 10:
                    break

    inbox_data = []
    for m in inbox_sql:
        inbox_data.append({
            'id': m.id,
            'title': m.display_title,
            'starts_at_display': m.starts_at_display,
            'location': m.location or '',
            'channel': m.channel_display,
            'sender': m.sender,
            'status': m.status,
            'received_at': iso_datetime(m.received_at),
        })

    # 3. Search Messages (Scan Logs)
    logs_sql = list(Message.objects.filter(user_filter).filter(
        Q(sender__icontains=q) |
        Q(source__icontains=q)
    ).order_by('-id')[:10])

    seen_msg_ids = {msg.id for msg in logs_sql}
    if len(logs_sql) < 10:
        candidates = Message.objects.filter(user_filter).exclude(id__in=seen_msg_ids).order_by('-id')[:50]
        for msg in candidates:
            if q_lower in (msg.body or '').lower() or q_lower in (msg.subject or '').lower():
                logs_sql.append(msg)
                if len(logs_sql) >= 10:
                    break

    logs_data = []
    for msg in logs_sql:
        logs_data.append({
            'id': msg.id,
            'sender': msg.sender or 'Contact',
            'group_name': msg.group_name,
            'channel': msg.channel_display,
            'body_snippet': (msg.body or '')[:120],
            'received_at_display': msg.received_at_display,
            'scanned_at_relative': msg.scanned_at_relative,
        })

    total_count = len(meetings_data) + len(inbox_data) + len(logs_data)

    return JsonResponse({
        'query': q,
        'total_count': total_count,
        'meetings': meetings_data,
        'inbox': inbox_data,
        'logs': logs_data,
    })


# ---------------------------------------------------------------------------
# Contact Management & .vcf Import
# ---------------------------------------------------------------------------

@require_http_methods(['GET'])
def api_contacts_list(request):
    """List saved contact aliases for the authenticated user with optional pagination and search."""
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Please sign in to continue.'}, status=401)

    import math
    from dashboard.models import ContactAlias
    q = request.GET.get('q', '').strip()
    qs = ContactAlias.objects.filter(user=request.user)
    if q:
        qs = qs.filter(Q(display_name__icontains=q) | Q(phone_number__icontains=q))

    total_count = qs.count()

    try:
        page = max(1, int(request.GET.get('page', 1)))
    except (ValueError, TypeError):
        page = 1

    try:
        page_size = min(max(1, int(request.GET.get('page_size', 50))), 500)
    except (ValueError, TypeError):
        page_size = 50

    offset = (page - 1) * page_size
    data = [{
        'id': c.id,
        'phone_number': c.phone_number,
        'display_name': c.display_name,
        'source': c.source,
        'created_at': iso_datetime(c.created_at),
    } for c in qs[offset:offset + page_size]]

    total_pages = max(1, math.ceil(total_count / page_size))

    return JsonResponse({
        'contacts': data,
        'total_count': total_count,
        'page': page,
        'page_size': page_size,
        'total_pages': total_pages,
    })


@csrf_exempt
@require_POST
def api_contact_create_or_update(request):
    """Add or update a single contact alias."""
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Please sign in to continue.'}, status=401)

    from dashboard.models import ContactAlias
    from dashboard.contacts import normalize_phone_number

    data = _get_request_json(request)
    display_name = data.get('display_name', '').strip()
    raw_phone = data.get('phone_number', '').strip()

    if not display_name:
        return JsonResponse({'success': False, 'error': 'Contact name is required.'}, status=400)
    if not raw_phone:
        return JsonResponse({'success': False, 'error': 'Phone number is required.'}, status=400)

    clean_phone = normalize_phone_number(raw_phone)
    if not clean_phone or len(re.sub(r'\D', '', clean_phone)) < 6:
        return JsonResponse({'success': False, 'error': 'Invalid phone number.'}, status=400)

    contact, created = ContactAlias.objects.update_or_create(
        user=request.user,
        phone_number=clean_phone,
        defaults={'display_name': display_name, 'source': 'manual'}
    )

    total_count = ContactAlias.objects.filter(user=request.user).count()

    return JsonResponse({
        'success': True,
        'created': created,
        'total_count': total_count,
        'contact': {
            'id': contact.id,
            'phone_number': contact.phone_number,
            'display_name': contact.display_name,
            'source': contact.source,
        }
    })


@csrf_exempt
@require_POST
def api_contacts_import_vcf(request):
    """
    Parse and import vCard (.vcf) contacts in fast, deduplicated batches.
    Supports preview mode (preview=true) or bulk save mode.
    """
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Please sign in to continue.'}, status=401)

    from django.db import transaction
    from dashboard.contacts import parse_vcard_content, normalize_phone_number
    from dashboard.models import ContactAlias

    vcf_text = ""
    is_preview = False
    incoming_contacts = []

    # Check for file upload
    if request.FILES.get('file'):
        file_obj = request.FILES['file']
        try:
            vcf_text = file_obj.read().decode('utf-8', errors='replace')
        except Exception:
            return JsonResponse({'success': False, 'error': 'Could not read uploaded .vcf file.'}, status=400)
        is_preview = request.POST.get('preview', 'true').lower() in {'true', '1', 'yes'}
    else:
        # Check JSON body
        data = _get_request_json(request)
        vcf_text = data.get('vcf_content', '')
        is_preview = bool(data.get('preview', False))
        incoming_contacts = data.get('contacts', [])

    def _bulk_save(contacts_list):
        unique_map = {}
        for item in contacts_list:
            raw_phone = item.get('phone') or item.get('phone_number') or ''
            phone = normalize_phone_number(raw_phone)
            name = (item.get('name') or item.get('display_name') or '').strip()
            if phone and name:
                # Deduplicate: if seen before, prefer non-empty and non-default names
                if phone not in unique_map or (unique_map[phone] == 'Unnamed Contact' and name != 'Unnamed Contact'):
                    unique_map[phone] = name

        if not unique_map:
            total = ContactAlias.objects.filter(user=request.user).count()
            return 0, total

        existing = {
            c.phone_number: c
            for c in ContactAlias.objects.filter(user=request.user, phone_number__in=list(unique_map.keys()))
        }

        to_create = []
        to_update = []
        for phone, name in unique_map.items():
            if phone in existing:
                contact = existing[phone]
                if contact.display_name != name:
                    contact.display_name = name
                    contact.source = 'vcf'
                    to_update.append(contact)
            else:
                to_create.append(ContactAlias(
                    user=request.user,
                    phone_number=phone,
                    display_name=name,
                    source='vcf',
                ))

        with transaction.atomic():
            if to_create:
                ContactAlias.objects.bulk_create(to_create, batch_size=500)
            if to_update:
                ContactAlias.objects.bulk_update(to_update, ['display_name', 'source'], batch_size=500)

        total = ContactAlias.objects.filter(user=request.user).count()
        return len(to_create) + len(to_update), total

    if incoming_contacts and not is_preview:
        imported_count, total_count = _bulk_save(incoming_contacts)
        return JsonResponse({
            'success': True,
            'imported_count': imported_count,
            'total_count': total_count,
        })

    if not vcf_text:
        return JsonResponse({'success': False, 'error': 'No vCard (.vcf) data provided.'}, status=400)

    parsed = parse_vcard_content(vcf_text)
    if is_preview:
        return JsonResponse({
            'success': True,
            'preview': True,
            'count': len(parsed),
            'contacts': parsed,
        })

    # Direct import without preview
    imported_count, total_count = _bulk_save(parsed)
    return JsonResponse({
        'success': True,
        'imported_count': imported_count,
        'total_count': total_count,
    })


@csrf_exempt
@require_http_methods(['POST', 'DELETE'])
def api_contact_delete(request, contact_id):
    """Delete a contact alias."""
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Please sign in to continue.'}, status=401)

    from dashboard.models import ContactAlias
    deleted, _ = ContactAlias.objects.filter(user=request.user, pk=contact_id).delete()
    return JsonResponse({'success': True, 'deleted': bool(deleted)})







