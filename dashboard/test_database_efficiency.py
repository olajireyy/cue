import base64
from datetime import timedelta
from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from dashboard.discovery_notifications import actionable, with_actionability
from dashboard.email_scanner import scan_account
from dashboard.gmail_oauth import fetch_gmail_messages, scan_rules_hash
from dashboard.models import (Alarm, EmailAccount, GmailScanReceipt, Meeting,
    MeetingNotification, Message, NativePushDevice, UserPreference)
from dashboard.services import local_now
from dashboard.views import _user_sync_version
from cue.watchers.email_watcher import RawEmail


class DatabaseEfficiencyTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('efficiency')
        self.pref = UserPreference.objects.create(user=self.user)
        self.account = EmailAccount.objects.create(user=self.user, auth_type='google',
            email='test@example.com', host='gmail')

    def test_rejected_gmail_is_skipped_until_detection_rules_change(self):
        raw = b'From: sender@example.com\nSubject: Hello\nMessage-ID: <one>\n\nJust saying hello.'
        detail = {'raw': base64.urlsafe_b64encode(raw).decode(), 'internalDate': '1792022400000'}
        def response(url, **kwargs):
            return Mock(json=Mock(return_value=detail if url.endswith('/one') else {'messages': [{'id': 'one'}]}))
        with patch('dashboard.gmail_oauth.access_token', return_value='test'), \
             patch('dashboard.gmail_oauth.httpx.get', side_effect=response) as get:
            self.assertEqual(scan_account(self.account), 0)
            self.assertEqual(GmailScanReceipt.objects.count(), 1)
            self.assertFalse(Message.objects.exists())
            get.reset_mock()
            self.assertEqual(scan_account(self.account), 0)
            self.assertEqual(get.call_count, 1)  # list only; no body download
            self.pref.trigger_keywords += ', hello'
            self.pref.save()
            get.reset_mock()
            fetch_gmail_messages(self.account)
            self.assertEqual(get.call_count, 2)

    def test_failed_ingestion_is_not_marked_scanned(self):
        raw = RawEmail('a', 'Hello', 'Hello', timezone.now(), 'id', 'provider')
        with patch('dashboard.gmail_oauth.fetch_gmail_messages', return_value=[raw]), \
             patch('dashboard.email_scanner.ingest_message', side_effect=RuntimeError('failed')):
            with self.assertRaises(RuntimeError):
                scan_account(self.account)
        self.assertFalse(GmailScanReceipt.objects.exists())

    def test_receipts_are_account_scoped_and_hash_tracks_only_rules(self):
        digest = scan_rules_hash(self.user.pk)
        self.pref.snooze_minutes = 10
        self.pref.save()
        self.assertEqual(scan_rules_hash(self.user.pk), digest)
        other = EmailAccount.objects.create(user=self.user, auth_type='google', email='other@example.com')
        GmailScanReceipt.objects.create(account=other, provider_id='one', rules_hash=digest)
        with patch('dashboard.gmail_oauth.access_token', return_value='test'), \
             patch('dashboard.gmail_oauth.httpx.get') as get:
            get.return_value.json.side_effect = [{'messages': [{'id': 'one'}]},
                {'raw': base64.urlsafe_b64encode(b'Subject: Hi\n\nHi').decode(), 'internalDate': '1792022400000'}]
            self.assertEqual(len(fetch_gmail_messages(self.account)), 1)

    def test_sync_version_does_not_select_message_bodies_or_grow_queries(self):
        meeting = Meeting.objects.create(user=self.user, status='confirmed', title='Meeting',
            starts_at=timezone.now() + timedelta(days=1), original_message='private body')
        Alarm.objects.create(meeting=meeting, remind_at=meeting.starts_at)
        MeetingNotification.objects.create(meeting=meeting, kind='alarm_set')
        with CaptureQueriesContext(connection) as small:
            first = _user_sync_version(self.user)
        MeetingNotification.objects.bulk_create([
            MeetingNotification(meeting=Meeting.objects.create(user=self.user, status='pending',
                starts_at=timezone.now() + timedelta(days=1)), kind='detected') for _ in range(20)])
        with CaptureQueriesContext(connection) as large:
            second = _user_sync_version(self.user)
        self.assertNotEqual(first, second)
        self.assertEqual(len(small), 3)
        self.assertEqual(len(small), len(large))
        self.assertFalse(any('"body"' in q['sql'] or '"original_message"' in q['sql'] for q in large))

    def test_sql_actionability_matches_existing_rules(self):
        now = local_now()
        for status in ('pending', 'confirmed', 'dismissed'):
            for offset in (-1, 1):
                for kind in ('detected', 'alarm_set'):
                    meeting = Meeting.objects.create(user=self.user, status=status,
                        starts_at=timezone.now() + timedelta(days=offset))
                    Alarm.objects.create(meeting=meeting, remind_at=meeting.starts_at)
                    MeetingNotification.objects.create(meeting=meeting, kind=kind)
        for dismissed, linked in ((False, False), (True, False), (False, True)):
            message = Message.objects.create(user=self.user, source='email', body='hello',
                received_at=timezone.now(), review_dismissed_at=timezone.now() if dismissed else None)
            if linked:
                Meeting.objects.create(user=self.user, source_message=message, starts_at=timezone.now())
            MeetingNotification.objects.create(message=message, kind='needs_review')
        expected = {u.pk: actionable(u, now) for u in MeetingNotification.objects.all()}
        actual = {u.pk: actionable(u, now) for u in with_actionability(MeetingNotification.objects.all(), now)}
        self.assertEqual(expected, actual)

    def test_recipientless_backlog_does_not_starve_active_device(self):
        from dashboard.native_push import dispatch_meeting_native_pushes
        other = User.objects.create_user('no-devices')
        for _ in range(101):
            meeting = Meeting.objects.create(user=other, status='pending', starts_at=timezone.now()+timedelta(days=1))
            MeetingNotification.objects.create(meeting=meeting, kind='detected')
        meeting = Meeting.objects.create(user=self.user, status='pending', starts_at=timezone.now()+timedelta(days=1))
        MeetingNotification.objects.create(meeting=meeting, kind='detected')
        NativePushDevice.objects.create(user=self.user, platform='android', token='test')
        with patch('dashboard.native_push.send_native_meeting_push', return_value=True) as send:
            self.assertEqual(dispatch_meeting_native_pushes(), 1)
        send.assert_called_once()

    def test_reset_clears_only_owners_scan_receipts(self):
        other = User.objects.create_user('other-owner')
        other_account = EmailAccount.objects.create(user=other, email='other@example.com')
        GmailScanReceipt.objects.create(account=self.account, provider_id='one', rules_hash='test')
        GmailScanReceipt.objects.create(account=other_account, provider_id='one', rules_hash='test')
        self.client.force_login(self.user)
        response = self.client.post('/api/settings/reset-all/')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(GmailScanReceipt.objects.filter(account=self.account).exists())
        self.assertTrue(GmailScanReceipt.objects.filter(account=other_account).exists())

    def test_repeat_eligibility_does_not_fetch_mail_content(self):
        from dashboard.discovery_notifications import prepare_repeats
        now = timezone.now()
        message = Message.objects.create(user=self.user, source='email', body='private text', received_at=now)
        notice = MeetingNotification.objects.create(message=message, kind='needs_review',
            native_sent_at=now-timedelta(days=2))
        with CaptureQueriesContext(connection) as queries:
            prepare_repeats(local_now())
        notice.refresh_from_db()
        self.assertEqual(notice.repeat_sequence, 1)
        self.assertFalse(any('"body"' in q['sql'] or '"original_message"' in q['sql'] for q in queries))

    def test_full_native_state_fetches_only_visible_notice_bodies(self):
        notices = []
        for index in range(20):
            message = Message.objects.create(user=self.user, source='email', body=f'Meeting details {index}',
                received_at=timezone.now())
            notices.append(MeetingNotification.objects.create(message=message, kind='needs_review').pk)
        self.client.force_login(self.user)
        with CaptureQueriesContext(connection) as queries:
            data = self.client.get('/api/native/alarm-state/').json()
        expected = list(reversed(notices))
        self.assertEqual(data['active_notifications'], expected)
        self.assertEqual([n['id'] for n in data['notification_previews']], expected[:12])
        content_queries = [q['sql'] for q in queries if '"messages"."body"' in q['sql']
                           and 'FROM "meeting_notifications"' in q['sql']]
        self.assertEqual(len(content_queries), 1)
        self.assertIn('IN (' + ', '.join(map(str, expected[:12])) + ')', content_queries[0])
