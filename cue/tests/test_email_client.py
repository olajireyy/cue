from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import MagicMock, patch

from cue.watchers.email_client import fetch_email_batch


class EmailClientTests(TestCase):
    def setUp(self):
        self.mail = MagicMock()
        self.mail.select.return_value = ('OK', [b'2'])
        self.mail.response.return_value = ('UIDVALIDITY', [b'123'])
        self.calls = []
        self.search = b'6 7'
        def uid(command, *args):
            self.calls.append((command, args))
            if command == 'search':
                return 'OK', [self.search]
            return 'OK', [(b'1 (UID 6 INTERNALDATE "12-Sep-2026 10:30:00 +0100" BODY[] {80}',
                b'From: sender@example.test\r\nSubject: Defense\r\nDate: Sat, 12 Sep 2026 09:30:00 +0000\r\n\r\nTomorrow at 3pm'), b')']
        self.mail.uid.side_effect = uid

    def fetch(self, **kwargs):
        args = dict(host='imap.example.test', email_address='example@example.test', password='test-only',
                    uid_validity='123', last_uid=5, since_datetime=datetime(2026, 9, 12, tzinfo=timezone.utc))
        args.update(kwargs)
        with patch('cue.watchers.email_client.imaplib.IMAP4_SSL', return_value=self.mail):
            return fetch_email_batch(**args)

    def test_read_only_peek_uses_uid_cursor_and_includes_read_mail(self):
        batch = self.fetch()
        self.mail.select.assert_called_once_with('INBOX', readonly=True)
        self.assertEqual(batch.last_uid, 7)
        self.assertEqual([m.message_id for m in batch.messages], ['123:6', '123:7'])
        self.assertNotIn('UNSEEN', self.calls[0][1][1])
        self.assertIn('UID 6:*', self.calls[0][1][1])
        self.assertIn('BODY.PEEK[]', self.calls[1][1][1])
        self.mail.logout.assert_called_once()

    def test_uidvalidity_change_resets_cursor(self):
        self.fetch(uid_validity='old', last_uid=999)
        self.assertIn('UID 1:*', self.calls[0][1][1])

    def test_batch_limit_processes_oldest_first(self):
        self.search = b'8 7 6'
        batch = self.fetch(limit=2)
        self.assertEqual(batch.last_uid, 7)

    def test_imap_star_does_not_replay_last_uid(self):
        self.search = b'5'
        batch = self.fetch()
        self.assertEqual(batch.messages, [])
        self.assertEqual(batch.last_uid, 5)

    def test_fetch_failure_is_not_reported_as_success(self):
        self.mail.uid.side_effect = [('OK', [b'6']), ('NO', [b'failed'])]
        with self.assertRaises(RuntimeError):
            self.fetch()
        self.mail.logout.assert_called_once()

    def test_pre_connection_mail_skipped_by_arrival_time(self):
        batch = self.fetch(since_datetime=datetime(2026, 9, 12, 12, tzinfo=timezone.utc))
        self.assertEqual(batch.messages, [])
        self.assertEqual(batch.last_uid, 7)
