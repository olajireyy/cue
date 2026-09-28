from pathlib import Path
import shutil
import uuid
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from dashboard.gmail_oauth import authorization_url, read_state
from dashboard.models import EmailAccount, WhatsAppSessionBackup
from dashboard.whatsapp_session_store import backup_profile, restore_profile


@override_settings(
    GOOGLE_OAUTH_CLIENT_ID='google-client-test',
    GOOGLE_OAUTH_CLIENT_SECRET='google-secret-test',
)
class GmailOAuthTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('oauth-user', password='test-pass-123')
        self.client.force_login(self.user)

    def test_authorization_state_is_signed_for_user(self):
        url = authorization_url(self.user.pk, 'https://cue.test/api/email/google/callback/')
        self.assertIn('accounts.google.com', url)
        state = url.split('state=', 1)[1]
        from urllib.parse import unquote
        self.assertEqual(read_state(unquote(state))['user_id'], self.user.pk)

    @patch('dashboard.gmail_oauth.gmail_profile', return_value={'emailAddress': 'owner@gmail.com'})
    @patch('dashboard.gmail_oauth.exchange_code', return_value={
        'access_token': 'access-secret', 'refresh_token': 'refresh-secret', 'expires_in': 3600,
    })
    def test_callback_stores_encrypted_tokens(self, _exchange, _profile):
        from django.core import signing
        state = signing.dumps({'user_id': self.user.pk}, salt='cue-google-oauth-v1', compress=True)
        response = self.client.get('/api/email/google/callback/', {'code': 'code', 'state': state})
        self.assertEqual(response.status_code, 302)
        account = EmailAccount.objects.get(user=self.user)
        self.assertEqual(account.auth_type, 'google')
        self.assertNotIn('access-secret', account.oauth_access_token)
        self.assertEqual(account.decrypted_access_token, 'access-secret')
        self.assertEqual(account.decrypted_refresh_token, 'refresh-secret')


class WhatsAppSessionBackupTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('wa-backup-user', password='test-pass-123')
        self.root = Path(__file__).resolve().parent.parent / ('.session-backup-test-' + uuid.uuid4().hex)
        self.root.mkdir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))

    def test_profile_round_trip_is_encrypted(self):
        source = self.root / 'source'
        (source / 'Default' / 'IndexedDB').mkdir(parents=True)
        (source / 'Local State').write_text('{"os_crypt":{}}', encoding='utf-8')
        (source / 'Default' / 'IndexedDB' / 'session.leveldb').write_bytes(b'private-session-state')
        self.assertTrue(backup_profile(self.user.pk, source))
        saved = WhatsAppSessionBackup.objects.get(user=self.user)
        self.assertNotIn('private-session-state', saved.encrypted_archive)
        target = self.root / 'restored'
        self.assertTrue(restore_profile(self.user.pk, target))
        restored = target / 'Default' / 'IndexedDB' / 'session.leveldb'
        self.assertEqual(restored.read_bytes(), b'private-session-state')

    def test_repeated_backup_reads_no_archive_and_skips_unchanged_writes(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        source = self.root / 'source'
        (source / 'Default').mkdir(parents=True)
        content = source / 'Default' / 'session'
        content.write_bytes(b'first-state')
        self.assertTrue(backup_profile(self.user.pk, source))
        with CaptureQueriesContext(connection) as queries:
            self.assertTrue(backup_profile(self.user.pk, source))
        statements = [entry['sql'].upper() for entry in queries]
        self.assertFalse(any('INSERT' in sql or 'UPDATE' in sql for sql in statements))
        self.assertFalse(any('ENCRYPTED_ARCHIVE' in sql for sql in statements))
        content.write_bytes(b'new-state')
        with CaptureQueriesContext(connection) as queries:
            self.assertTrue(backup_profile(self.user.pk, source))
        self.assertFalse(any('ENCRYPTED_ARCHIVE' in entry['sql'].upper() and entry['sql'].lstrip().upper().startswith('SELECT') for entry in queries))
        target = self.root / 'restored'
        self.assertTrue(restore_profile(self.user.pk, target))
        self.assertEqual((target / 'Default' / 'session').read_bytes(), b'new-state')
