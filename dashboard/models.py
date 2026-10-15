import re
from datetime import datetime, timedelta
from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User
from dashboard.credential_crypto import EncryptedTextField


def _to_naive_dt(dt_str):
    """Helper to convert ISO string or datetime to naive datetime object."""
    if not dt_str:
        return None
    try:
        if isinstance(dt_str, datetime):
            dt = dt_str
        else:
            clean_str = str(dt_str).replace('Z', '+00:00')
            dt = datetime.fromisoformat(clean_str)
        if dt.tzinfo is not None:
            dt = timezone.make_naive(dt, timezone.get_default_timezone())
        return dt
    except Exception:
        try:
            return datetime.strptime(str(dt_str)[:19], "%Y-%m-%d %H:%M:%S")
        except Exception:
            return None


def _to_aware_dt(value):
    """Return a timezone-aware value suitable for DateTimeField writes."""
    parsed = _to_naive_dt(value)
    if parsed is None:
        return None
    return timezone.make_aware(parsed, timezone.get_default_timezone())


def iso_datetime(value):
    """Serialize database datetimes without losing cursor precision."""
    return value.isoformat() if isinstance(value, datetime) else value


class UserPreference(models.Model):
    """Stores user specific keyword preferences, lead times, and sound options."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='cue_preference')
    # Existing accounts (including those without preferences yet) skip setup.
    # Registration explicitly opts new accounts into the guided flow.
    onboarding_completed = models.BooleanField(default=True)
    onboarding_manual = models.BooleanField(default=False)
    rules_reviewed = models.BooleanField(default=False)
    reminder_minutes_before = models.IntegerField(default=15)
    default_reminder_tier = models.CharField(max_length=20, default='standard', blank=True)
    default_custom_advance = models.CharField(max_length=20, blank=True, null=True, default='weekly')
    default_custom_same_day = models.CharField(max_length=20, blank=True, null=True, default='2_hours')
    auto_alarm = models.BooleanField(default=False)
    trigger_keywords = models.TextField(
        default="schedule, scheduled, meeting, standup, call, interview, sync, zoom, teams, lecture, class, session, webinar, catch up, appointment, deadline, reminder, training, discussion, 1:1"
    )
    ignore_keywords = models.TextField(
        default="forwarded, out of office, auto-reply"
    )
    delivery_options = models.JSONField(default=dict, blank=True)
    sound_enabled = models.BooleanField(default=True)
    notice_repeat = models.CharField(max_length=8, default='auto')
    notification_sound = models.CharField(max_length=64, default='cue')
    alarm_sound = models.CharField(max_length=64, default='morning')
    snooze_minutes = models.PositiveSmallIntegerField(default=5)
    repeat_chime = models.BooleanField(default=True)
    immersive_alarm = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'user_preferences'
        constraints = [
            models.CheckConstraint(condition=models.Q(reminder_minutes_before__gte=0), name='pref_reminder_minutes_nonnegative'),
            models.CheckConstraint(condition=models.Q(reminder_minutes_before__lte=30), name='pref_advance_max_30m'),
            models.CheckConstraint(condition=models.Q(snooze_minutes__gte=1) & models.Q(snooze_minutes__lte=1440), name='pref_snooze_minutes_range'),
            models.CheckConstraint(condition=models.Q(alarm_sound__in=['morning', 'crystal', 'cue', 'soft', 'urgent', 'radar', 'siren', 'pulse']) | models.Q(alarm_sound__startswith='custom_'), name='pref_alarm_sound_valid'),
            models.CheckConstraint(condition=models.Q(default_reminder_tier__in=['standard', 'intensive', 'gentle', 'custom']), name='pref_reminder_tier_valid'),
        ]

    def __str__(self):
        return f"Preferences for {self.user.username if self.user else 'Default'}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self._sync_keyword_rows('trigger', self.trigger_keywords)
        self._sync_keyword_rows('ignore', self.ignore_keywords)

    def _sync_keyword_rows(self, kind, raw_value):
        values = list(dict.fromkeys(
            item.strip().casefold() for item in (raw_value or '').split(',') if item.strip()
        ))
        PreferenceKeyword.objects.filter(preference=self, kind=kind).delete()
        PreferenceKeyword.objects.bulk_create([
            PreferenceKeyword(preference=self, kind=kind, keyword=value, position=position)
            for position, value in enumerate(values)
        ])

    def get_trigger_list(self):
        rows = list(self.keywords.filter(kind='trigger').order_by('position').values_list('keyword', flat=True)) if self.pk else []
        return rows or [k.strip() for k in self.trigger_keywords.split(',') if k.strip()]

    def get_ignore_list(self):
        rows = list(self.keywords.filter(kind='ignore').order_by('position').values_list('keyword', flat=True)) if self.pk else []
        return rows or [k.strip() for k in self.ignore_keywords.split(',') if k.strip()]


class PreferenceKeyword(models.Model):
    """Normalized trigger and ignore keywords for one user's detection rules."""
    preference = models.ForeignKey(UserPreference, on_delete=models.CASCADE, related_name='keywords')
    kind = models.CharField(max_length=8, choices=(('trigger', 'Trigger'), ('ignore', 'Ignore')))
    keyword = models.CharField(max_length=100)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = 'preference_keywords'
        ordering = ['kind', 'position', 'id']
        constraints = [
            models.UniqueConstraint(fields=['preference', 'kind', 'keyword'], name='unique_preference_keyword'),
            models.CheckConstraint(condition=models.Q(kind__in=['trigger', 'ignore']), name='preference_keyword_kind_valid'),
        ]
        indexes = [models.Index(fields=['preference', 'kind', 'position'], name='pref_keyword_lookup_idx')]


class GmailScanReceipt(models.Model):
    """Successful scans, including irrelevant mail, without storing mail bodies."""
    account = models.ForeignKey('EmailAccount', on_delete=models.CASCADE, related_name='scan_receipts')
    provider_id = models.CharField(max_length=255)
    rules_hash = models.CharField(max_length=64)
    scanned_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['account', 'provider_id'], name='gmail_scan_account_message')]


class EmailAccount(models.Model):
    """Configured OAuth or IMAP email accounts."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='email_accounts')
    name = models.CharField(max_length=100, default='Personal Email')
    host = models.CharField(max_length=255)
    port = models.IntegerField(default=993)
    email = models.EmailField()
    password = models.TextField(blank=True, default='')
    auth_type = models.CharField(max_length=16, default='imap', choices=(('imap', 'IMAP'), ('google', 'Google OAuth')))
    oauth_access_token = models.TextField(blank=True, default='')
    oauth_refresh_token = models.TextField(blank=True, default='')
    oauth_expires_at = models.DateTimeField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    last_scanned_at = models.DateTimeField(blank=True, null=True)
    imap_uid_validity = models.CharField(max_length=100, default='', blank=True)
    imap_last_uid = models.PositiveBigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'email_accounts'
        indexes = [models.Index(fields=['user', 'is_active'], name='email_user_active_idx')]

    def save(self, *args, **kwargs):
        from dashboard.credential_crypto import encrypt_credential
        self.password = encrypt_credential(self.password)
        self.oauth_access_token = encrypt_credential(self.oauth_access_token)
        self.oauth_refresh_token = encrypt_credential(self.oauth_refresh_token)
        super().save(*args, **kwargs)

    @property
    def decrypted_password(self):
        from dashboard.credential_crypto import decrypt_credential
        return decrypt_credential(self.password)

    @property
    def decrypted_access_token(self):
        from dashboard.credential_crypto import decrypt_credential
        return decrypt_credential(self.oauth_access_token)

    @property
    def decrypted_refresh_token(self):
        from dashboard.credential_crypto import decrypt_credential
        return decrypt_credential(self.oauth_refresh_token)

    def __str__(self):
        return f"{self.email} ({self.host})"

    @property
    def last_scanned_display(self):
        """Format last_scanned_at timestamp into clean, friendly hour/min format."""
        if not self.last_scanned_at:
            return None
        dt = _to_naive_dt(self.last_scanned_at)
        if not dt:
            return str(self.last_scanned_at)[:16]
        now = datetime.now()
        time_part = dt.strftime('%I:%M %p').lstrip('0')
        if dt.date() == now.date():
            return f"Today at {time_part}"
        elif dt.date() == (now.date() - timedelta(days=1)):
            return f"Yesterday at {time_part}"
        elif dt.year == now.year:
            return f"{dt.strftime('%b %d')} at {time_part}"
        else:
            return f"{dt.strftime('%b %d, %Y')} at {time_part}"


class WhatsAppSessionBackup(models.Model):
    """Encrypted Chromium profile snapshot used to survive stateless host restarts."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='whatsapp_session_backup')
    encrypted_archive = models.TextField()
    archive_sha256 = models.CharField(max_length=64)
    uncompressed_size = models.PositiveBigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'whatsapp_session_backups'


class Message(models.Model):
    """Raw message stream captured from WhatsApp, Email, or Direct Ingest."""
    provider_id = models.CharField(max_length=128, blank=True, default="", db_index=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='messages', db_column='user_id')
    source = models.CharField(max_length=100)
    sender = models.CharField(max_length=200, blank=True, null=True)
    subject = EncryptedTextField(blank=True, null=True)
    body = EncryptedTextField()
    received_at = models.DateTimeField()
    processed = models.BooleanField(default=False)
    review_dismissed_at = models.DateTimeField(null=True, blank=True)
    capture_status = models.CharField(max_length=12, default='full')
    capture_source = models.CharField(max_length=20, default='message')
    capture_checked_at = models.DateTimeField(null=True, blank=True)
    review_details = models.JSONField(default=dict, blank=True)
    ingestion_key = models.CharField(max_length=64, null=True, blank=True, unique=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'messages'
        ordering = ['-id']
        indexes = [
            models.Index(fields=['user', 'processed', 'received_at'], name='msg_user_processed_idx'),
            models.Index(fields=['user', 'created_at'], name='msg_user_created_idx'),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(capture_status__in=['full', 'preview', 'unverified']), name='message_capture_status_valid'),
        ]

    def __str__(self):
        return f"[{self.source}] From {self.sender or 'Unknown'}: {self.body[:40]}"

    @property
    def channel_display(self):
        src = (self.source or "").lower()
        if "whatsapp" in src:
            return "WhatsApp"
        elif "email" in src:
            return "Email"
        elif "telegram" in src:
            return "Telegram"
        return "Direct Ingest"

    @property
    def is_group(self):
        src = (self.source or "")
        return "@" in src or "group" in src.lower()

    @property
    def group_name(self):
        if "@" in (self.source or ""):
            return self.source.split("@", 1)[1].strip()
        return None

    @property
    def received_at_dt(self):
        return _to_naive_dt(self.received_at)

    @property
    def created_at_dt(self):
        return _to_naive_dt(self.created_at)

    @property
    def received_at_display(self):
        dt = self.received_at_dt
        if not dt:
            return self.received_at
        now = datetime.now()
        if dt.date() == now.date():
            return dt.strftime('Today at %I:%M %p')
        elif dt.date() == (now.date() - timedelta(days=1)):
            return dt.strftime('Yesterday at %I:%M %p')
        else:
            return dt.strftime('%b %d, %Y at %I:%M %p')

    @property
    def received_at_time_only(self):
        dt = self.received_at_dt
        if not dt:
            return ""
        return dt.strftime('%I:%M %p')

    @property
    def received_at_relative(self):
        dt = self.received_at_dt
        if not dt:
            return ""
        now = datetime.now()
        diff = now - dt
        seconds = int(diff.total_seconds())
        if seconds < 0:
            return "just now"
        elif seconds < 20:
            return "just now"
        elif seconds < 60:
            return f"{seconds}s ago"
        elif seconds < 3600:
            return f"{seconds // 60}m ago"
        elif seconds < 86400:
            return f"{seconds // 3600}h ago"
        else:
            return f"{diff.days}d ago"

    @property
    def created_at_display(self):
        dt = self.created_at_dt
        if not dt:
            return "Recently"
        now = datetime.now()
        if dt.date() == now.date():
            return dt.strftime('Today at %I:%M %p')
        elif dt.date() == (now.date() - timedelta(days=1)):
            return dt.strftime('Yesterday at %I:%M %p')
        else:
            return dt.strftime('%b %d, %Y at %I:%M %p')

    @property
    def created_at_time_only(self):
        dt = self.created_at_dt
        if not dt:
            return ""
        return dt.strftime('%I:%M %p')

    @property
    def scanned_at_relative(self):
        dt = self.created_at_dt
        if not dt:
            return "Scanned recently"
        now = datetime.now()
        diff = now - dt
        seconds = int(diff.total_seconds())
        if seconds < 0:
            return "Scanned just now"
        elif seconds < 20:
            return "Scanned just now"
        elif seconds < 60:
            return f"Scanned {seconds}s ago"
        elif seconds < 3600:
            return f"Scanned {seconds // 60}m ago"
        elif seconds < 86400:
            return f"Scanned {seconds // 3600}h ago"
        else:
            return f"Scanned {diff.days}d ago"


class Meeting(models.Model):
    alarm_options = models.JSONField(default=dict, blank=True)
    """Extracted meetings from messages."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='meetings', db_column='user_id')
    title = models.CharField(max_length=500)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(blank=True, null=True)
    location = models.CharField(max_length=300, blank=True, null=True)
    source = models.CharField(max_length=100)
    original_message = EncryptedTextField(blank=True, null=True)
    status = models.CharField(max_length=20, default='pending')  # pending, confirmed, dismissed
    source_message = models.ForeignKey(
        Message, on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column='source_message_id',
        related_name='extracted_meetings'
    )
    created_at = models.DateTimeField(default=timezone.now)
    is_edited = models.BooleanField(default=False)
    review_outcome = models.CharField(max_length=12, blank=True, default='')
    original_title = models.CharField(max_length=500, blank=True, null=True)
    original_starts_at = models.DateTimeField(blank=True, null=True)
    original_location = models.CharField(max_length=300, blank=True, null=True)
    reminder_tier = models.CharField(max_length=20, default='standard', blank=True)
    reminder_lead_minutes = models.PositiveIntegerField(null=True, blank=True)
    custom_advance_interval = models.CharField(max_length=20, blank=True, null=True)
    custom_same_day_interval = models.CharField(max_length=20, blank=True, null=True)
    match_status = models.CharField(max_length=24, default='unique', blank=True)
    match_confidence = models.FloatField(default=0.0)
    source_count = models.PositiveIntegerField(default=1)
    related_meeting = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='matching_candidates',
    )

    class Meta:
        db_table = 'meetings'
        ordering = ['starts_at']
        indexes = [
            models.Index(fields=['user', 'status', 'starts_at'], name='meeting_user_status_idx'),
            models.Index(fields=['user', 'created_at'], name='meeting_user_created_idx'),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(status__in=['pending', 'confirmed', 'dismissed']), name='meeting_status_valid'),
            models.CheckConstraint(condition=models.Q(ends_at__isnull=True) | models.Q(ends_at__gte=models.F('starts_at')), name='meeting_end_after_start'),
            models.CheckConstraint(condition=models.Q(match_confidence__gte=0.0) & models.Q(match_confidence__lte=1.0), name='meeting_confidence_range'),
            models.CheckConstraint(condition=models.Q(reminder_lead_minutes__isnull=True) | models.Q(reminder_lead_minutes__lte=30), name='meeting_advance_max_30m'),
        ]

    def __str__(self):
        return f"{self.title} ({self.status})"

    @property
    def channel_display(self):
        src = (self.source or "").lower()
        if "whatsapp" in src:
            return "WhatsApp"
        elif "email" in src:
            return "Email"
        elif "telegram" in src:
            return "Telegram"
        return "Direct Ingest"

    @property
    def starts_at_dt(self):
        return _to_naive_dt(self.starts_at)

    @property
    def ends_at_dt(self):
        return _to_naive_dt(self.ends_at)

    @property
    def is_expired(self):
        dt = self.starts_at_dt
        if not dt:
            return False
        return dt < datetime.now()

    @property
    def event_status_display(self):
        if self.status == 'dismissed':
            return 'Dismissed'
        if self.is_expired:
            return 'Expired'
        if self.status == 'confirmed':
            return 'Upcoming'
        return 'Pending'

    @property
    def starts_at_display(self):
        dt = self.starts_at_dt
        if not dt:
            return self.starts_at
        return dt.strftime('%A, %b %d at %I:%M %p')

    @property
    def parsed_title_info(self):
        t = (self.title or "").strip()
        sender = ""
        group = ""
        try:
            if self.source_message_id:
                sm = self.source_message
                if sm:
                    sender = sm.sender or ""
                    if sm.is_group:
                        group = sm.group_name or ""
        except Exception:
            pass

        m = re.match(r'^(.*?)\s*\(from\s+(.*?)\)$', t, flags=re.IGNORECASE)
        if m:
            keyword = m.group(1).strip()
            attr = m.group(2).strip()
            if " in " in attr:
                parts = attr.split(" in ", 1)
                if not sender:
                    sender = parts[0].strip()
                if not group:
                    group = parts[1].strip()
            else:
                is_grp_phrase = any(w in attr.lower() for w in ["group", "team", "channel", "community", "hub", "challenge", "sogsolutions", "tech space"])
                if not sender and not group:
                    if is_grp_phrase:
                        group = attr
                    else:
                        sender = attr
        else:
            keyword = t

        if not group and self.source and "@" in self.source:
            group = self.source.split("@", 1)[1].strip()
        if not sender and self.source and ":" in self.source:
            s_cand = self.source.split(":", 1)[1].split("@")[0].strip()
            if not group or s_cand.lower() != group.lower():
                sender = s_cand

        if not sender and self.original_message and not self.source_message_id:
            raw_msg = re.sub(r'[\u202a\u202c\u200e\u200f\ufeff\xa0\u00a0]', ' ', self.original_message).strip()
            m_lead = re.match(r'^(?:~?\s*([A-Za-z0-9_\-\. ]{2,30})[\s\n]*:[\s\n]*)+', raw_msg)
            if m_lead:
                lead_name = m_lead.group(1).strip()
                if lead_name.lower() not in ("whatsapp", "group", "message"):
                    sender = lead_name
            else:
                m_trail = re.search(r'[\s\n]+~?([A-Za-z][A-Za-z0-9_\-\.]{1,25})$', raw_msg)
                if m_trail:
                    cand = m_trail.group(1).strip()
                    non_authors = {'today', 'tomorrow', 'tonight', 'morning', 'afternoon', 'evening', 'night', 'soon', 'now', 'am', 'pm', 'call', 'meeting', 'zoom', 'teams', 'class', 'here', 'there', 'link'}
                    if cand.lower() not in non_authors:
                        sender = cand

        if sender and group and sender.strip().lower() == group.strip().lower():
            is_grp = any(w in sender.lower() for w in ["group", "team", "channel", "community", "hub", "challenge", "sogsolutions", "tech space"])
            if is_grp:
                sender = ""
            else:
                group = ""

        return {
            "keyword": keyword or "Meeting",
            "sender": sender,
            "group": group
        }

    @property
    def keyword_display(self):
        return self.parsed_title_info.get("keyword", "Meeting")

    @property
    def sender_display(self):
        return self.parsed_title_info.get("sender", "")

    @property
    def display_title(self):
        """Keep legacy auto-generated attribution out of the event heading."""
        if self.is_edited:
            return self.title
        return re.sub(r'\s*\(from\s+.+\)\s*$', '', self.title or '', flags=re.I).strip() or self.title

    @property
    def source_caption(self):
        info = self.parsed_title_info
        sender = info.get('sender', '').strip()
        group = info.get('group', '').strip()
        if sender.casefold() in {'direct ingest', 'unknown sender', 'unknown'}:
            sender = ''
        if sender and group:
            return f'From {sender} in {group}'
        if sender:
            return f'From {sender}'
        if group:
            return f'In {group}'
        return ''

    @property
    def group_display(self):
        return self.parsed_title_info.get("group", "")

    @property
    def keyword_theme(self):
        kw = self.keyword_display.lower()
        if "interview" in kw:
            return {"bg": "#EFF6FF", "color": "#1D4ED8", "border": "#BFDBFE"}
        elif "class" in kw or "lecture" in kw:
            return {"bg": "#EEF2FF", "color": "#4338CA", "border": "#C7D2FE"}
        elif "standup" in kw or "sync" in kw or "meeting" in kw:
            return {"bg": "#F0FDF4", "color": "#15803D", "border": "#BBF7D0"}
        elif "webinar" in kw or "training" in kw or "session" in kw:
            return {"bg": "#FAF5FF", "color": "#7E22CE", "border": "#E9D5FF"}
        elif "call" in kw or "1:1" in kw:
            return {"bg": "#FFF7ED", "color": "#C2410C", "border": "#FFEDD5"}
        elif "deadline" in kw or "reminder" in kw:
            return {"bg": "#FEF2F2", "color": "#B91C1C", "border": "#FECACA"}
        return {"bg": "#F8FAFC", "color": "#334155", "border": "#E2E8F0"}

    @property
    def scanned_at_relative(self):
        if self.source_message:
            return self.source_message.scanned_at_relative
        return "Scanned recently"

    @property
    def original_starts_at_display(self):
        if not self.original_starts_at:
            return ""
        dt = _to_naive_dt(self.original_starts_at)
        if not dt:
            return self.original_starts_at
        return dt.strftime('%A, %b %d at %I:%M %p')

    @property
    def sent_at_time_only(self):
        if self.source_message:
            return self.source_message.received_at_time_only
        return ""

    @property
    def received_at(self):
        if self.source_message:
            return self.source_message.received_at_display
        return self.created_at_display if hasattr(self, 'created_at_display') else ""

    @property
    def sent_at_exact(self):
        return self.received_at

    @property
    def received_at_display(self):
        return self.received_at

    @property
    def reminder_tier_display(self):
        tier = (self.reminder_tier or 'standard').lower()
        if tier == 'intensive':
            return 'Intensive (High Urgency)'
        elif tier == 'gentle':
            return 'Gentle (Low Urgency)'
        elif tier == 'custom':
            return 'Custom Cadence'
        return 'Standard (Balanced)'

    @property
    def reminder_schedule_summary(self):
        tier = (self.reminder_tier or 'standard').lower()
        if tier == 'gentle':
            return '1d & 30m before'
        elif tier == 'intensive':
            return '30d, 14d, 7d, 3d, 1d, 6h, 3h, 1h & 30m before'
        elif tier == 'custom':
            adv = (self.custom_advance_interval or 'weekly').replace('_', ' ')
            same = (self.custom_same_day_interval or '2_hours').replace('_', ' ')
            return f"{adv.capitalize()}, every {same} & 30m before"
        return '7d, 3d, 1d, 2h & 30m before'


class MeetingEvidence(models.Model):
    """Every message that created, repeated, or updated a meeting."""
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name='evidence')
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='meeting_evidence')
    decision = models.CharField(max_length=24, default='created')
    extracted_title = models.CharField(max_length=500)
    extracted_starts_at = models.DateTimeField()
    extracted_location = models.CharField(max_length=300, blank=True, default='')
    confidence = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'meeting_evidence'
        constraints = [
            models.UniqueConstraint(fields=['meeting', 'message'], name='unique_meeting_message_evidence'),
        ]


def compute_reminder_schedule(starts_at_dt, tier='standard', custom_advance=None, custom_same_day=None, *, now=None):
    """
    Compute list of future reminder timestamps (datetime) leading up to an event.
    Hardcoded rule: Always includes a fixed 30-minute reminder.
    """
    if not starts_at_dt:
        return []

    now = _to_naive_dt(now) if now is not None else _to_naive_dt(timezone.now())
    starts_at_dt = _to_naive_dt(starts_at_dt)
    schedule = set()

    # 1. Mandatory hardcoded 30-minute reminder
    fixed_30m = starts_at_dt - timedelta(minutes=30)
    if fixed_30m > now:
        schedule.add(fixed_30m)

    # 2. Tiered advance notifications
    tier_norm = (tier or 'standard').lower()
    if tier_norm == 'gentle':
        # 1 day before
        t = starts_at_dt - timedelta(days=1)
        if t > now:
            schedule.add(t)

    elif tier_norm == 'intensive':
        for days in [30, 14, 7, 3, 1]:
            t = starts_at_dt - timedelta(days=days)
            if t > now:
                schedule.add(t)
        for hrs in [6, 3, 1]:
            t = starts_at_dt - timedelta(hours=hrs)
            if t > now:
                schedule.add(t)

    elif tier_norm == 'custom':
        custom_advance = custom_advance or 'weekly'
        custom_same_day = custom_same_day or '2_hours'
        total_days = max(0, (starts_at_dt - now).days)
        step_days = 1
        if custom_advance == '2_days':
            step_days = 2
        elif custom_advance == 'weekly':
            step_days = 7
        elif custom_advance == '2_weeks':
            step_days = 14
        elif custom_advance == 'monthly':
            step_days = 30

        cur_day = step_days
        while cur_day <= total_days:
            t = starts_at_dt - timedelta(days=cur_day)
            if t > now:
                schedule.add(t)
            cur_day += step_days

        if custom_same_day == '1_hour':
            for h in range(1, 12):
                t = starts_at_dt - timedelta(hours=h)
                if t > now:
                    schedule.add(t)
        elif custom_same_day == '2_hours':
            for h in [2, 4, 6, 8, 10]:
                t = starts_at_dt - timedelta(hours=h)
                if t > now:
                    schedule.add(t)
        elif custom_same_day == '5_hours':
            for h in [5, 10]:
                t = starts_at_dt - timedelta(hours=h)
                if t > now:
                    schedule.add(t)
    else:
        # Standard (Default)
        for days in [7, 3, 1]:
            t = starts_at_dt - timedelta(days=days)
            if t > now:
                schedule.add(t)
        t_2h = starts_at_dt - timedelta(hours=2)
        if t_2h > now:
            schedule.add(t_2h)

    return sorted(list(schedule))


def format_reminder_interval(minutes: int) -> str:
    """Convert minutes integer into human-friendly interval string."""
    if not minutes or minutes <= 0:
        return "At time of event"
    if minutes < 60:
        return f"{minutes}m before"
    if minutes < 1440:
        hours = minutes // 60
        rem_mins = minutes % 60
        if rem_mins == 0:
            return f"{hours}h before" if hours != 1 else "1h before"
        return f"{hours}h {rem_mins}m before"
    days = minutes // 1440
    rem_hours = (minutes % 1440) // 60
    if rem_hours == 0:
        return f"{days}d before" if days != 1 else "1d before"
    return f"{days}d {rem_hours}h before"



class Alarm(models.Model):
    """Scheduled notifications and full alarms linked to meetings."""
    kind = models.CharField(max_length=12, default="alarm", choices=[("alarm", "Alarm"), ("reminder", "Reminder"), ("heads_up", "Advance alert")])
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name='alarms', db_column='meeting_id')
    remind_at = models.DateTimeField()
    triggered = models.BooleanField(default=False)
    acknowledged_at = models.DateTimeField(blank=True, null=True)
    snoozed_at = models.DateTimeField(blank=True, null=True)
    automatic_snooze_count = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)
    push_sent_at = models.DateTimeField(blank=True, null=True)
    desktop_alerted_at = models.DateTimeField(blank=True, null=True)
    native_sent_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'alarms'
        ordering = ['remind_at']
        indexes = [models.Index(fields=['meeting', 'triggered', 'remind_at'], name='alarm_due_idx')]
        constraints = [
            models.UniqueConstraint(fields=['meeting', 'remind_at'], name='unique_meeting_reminder_time'),
        ]

    def __str__(self):
        return f"Alarm for {self.meeting.title if self.meeting else 'Meeting'} at {self.remind_at}"

    @property
    def status_label(self):
        if self.triggered:
            if self.kind == 'reminder' and self.acknowledged_at:
                return 'delivered'
            return 'dismissed' if self.acknowledged_at else 'missed'
        if self.remind_at < timezone.now() - timedelta(minutes=15):
            return 'missed'
        if self.snoozed_at:
            return 'snoozed'
        return 'ringing' if self.remind_at <= timezone.now() else 'scheduled'

    @property
    def remind_at_dt(self):
        return _to_naive_dt(self.remind_at)

    @property
    def remind_at_display(self):
        dt = self.remind_at_dt
        if not dt:
            return self.remind_at
        return dt.strftime('%A, %b %d at %I:%M %p')


class MeetingNotification(models.Model):
    """A durable notification queued when Cue detects or auto-schedules an event."""
    meeting = models.OneToOneField(
        Meeting, on_delete=models.CASCADE, related_name='discovery_notification', null=True, blank=True
    )
    message = models.OneToOneField(Message, on_delete=models.CASCADE, null=True, blank=True, related_name='review_notification')
    repeat_sequence = models.PositiveIntegerField(default=0)
    repeat_started_at = models.DateTimeField(null=True, blank=True)
    web_delivered = models.JSONField(default=list, blank=True)
    native_delivered = models.JSONField(default=list, blank=True)
    kind = models.CharField(max_length=20, choices=(
        ('needs_review', 'Needs review'),
        ('detected', 'Detected'),
        ('alarm_set', 'Alarm set'),
    ))
    web_sent_at = models.DateTimeField(blank=True, null=True)
    native_sent_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'meeting_notifications'
        ordering = ['created_at']

    @property
    def interval_display(self):
        alarm = self.meeting.alarms.order_by('remind_at', 'id').first() if self.meeting_id else None
        if self.meeting and alarm and self.meeting.starts_at_dt and alarm.remind_at_dt:
            diff_mins = int((self.meeting.starts_at_dt - alarm.remind_at_dt).total_seconds() / 60)
            if diff_mins >= 0:
                return format_reminder_interval(diff_mins)
        return "15m before"


class WhatsAppSocketSession(models.Model):
    """Encrypted linked-device keys for the browser-free WhatsApp worker."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='whatsapp_socket_session')
    encrypted_state = models.TextField()
    encrypted_queue = models.TextField(blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'whatsapp_socket_sessions'


class WhatsAppSocketRecord(models.Model):
    """Latest encrypted change for one key (or credentials) over the snapshot."""
    session = models.ForeignKey(WhatsAppSocketSession, on_delete=models.CASCADE, related_name='records')
    key_hash = models.CharField(max_length=64)
    encrypted_record = models.TextField()

    class Meta:
        db_table = 'whatsapp_socket_records'
        constraints = [models.UniqueConstraint(fields=['session', 'key_hash'], name='wa_record_unique')]


class PushSubscription(models.Model):
    """A browser push endpoint owned by one signed-in Cue user."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='push_subscriptions')
    endpoint = models.TextField(unique=True)
    p256dh = models.TextField()
    auth = models.TextField()
    is_active = models.BooleanField(default=True)
    failure_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_success_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'push_subscriptions'

    def __str__(self):
        return f'Push subscription for {self.user_id}'


class NativePushDevice(models.Model):
    """One authenticated iOS APNs or Android FCM installation."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='native_push_devices')
    platform = models.CharField(max_length=8)
    token = models.CharField(max_length=512, unique=True)
    scheduled_alarms = models.JSONField(default=dict, blank=True)
    delivered_alarms = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    last_success_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'native_push_devices'
        constraints = [
            models.CheckConstraint(condition=models.Q(platform__in=['ios', 'android']), name='native_platform_valid'),
        ]


class GoogleLinkAttempt(models.Model):
    token = models.CharField(max_length=64, primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(default=timezone.now)


class CustomSound(models.Model):
    import uuid
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='custom_sounds')
    name = models.CharField(max_length=64)
    audio = models.BinaryField()
    duration_seconds = models.FloatField()
    created_at = models.DateTimeField(default=timezone.now)


class ContactAlias(models.Model):
    """Maps a normalized phone number or contact identifier to a user-defined display name."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='contact_aliases')
    phone_number = models.CharField(max_length=64, db_index=True)
    display_name = models.CharField(max_length=150)
    source = models.CharField(max_length=32, default='vcf')
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'contact_aliases'
        ordering = ['display_name', 'phone_number']
        constraints = [
            models.UniqueConstraint(fields=['user', 'phone_number'], name='unique_user_contact_alias')
        ]

    def __str__(self):
        return f"{self.display_name} ({self.phone_number})"

