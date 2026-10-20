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
        'access_token': 'access-secret', 'refresh_token': 'refresh-secret', 'expires_in': 3600, 'scope': 'https://www.googleapis.com/auth/gmail.readonly',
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

    @patch('dashboard.gmail_oauth.gmail_profile')
    @patch('dashboard.gmail_oauth.exchange_code')
    def test_missing_read_permission_cannot_create_or_replace_account(self, exchange, profile):
        from django.core import signing
        from dashboard.models import GoogleLinkAttempt
        existing = EmailAccount.objects.create(
            user=self.user, email='owner@gmail.com', name='Existing Gmail',
            host='gmail.googleapis.com', auth_type='google',
            oauth_access_token='original-access', oauth_refresh_token='original-refresh',
        )
        original = EmailAccount.objects.values().get(pk=existing.pk)
        for native in (False, True):
            for scope in (None, '', 'openid email', 'https://www.googleapis.com/auth/gmail.metadata',
                          'https://www.googleapis.com/auth/gmail.readonly.extra'):
                with self.subTest(native=native, scope=scope):
                    state_data = {'user_id': self.user.pk}
                    if native:
                        attempt = GoogleLinkAttempt.objects.create(user=self.user, token='scope-test')
                        state_data['native_nonce'] = attempt.token
                    state = signing.dumps(state_data, salt='cue-google-oauth-v1', compress=True)
                    exchange.return_value = {'access_token': 'new', 'refresh_token': 'new', 'scope': scope}
                    # A callback query parameter must not substitute for Google's token response.
                    response = self.client.get('/api/email/google/callback/', {
                        'code': 'code', 'state': state,
                        'scope': 'https://www.googleapis.com/auth/gmail.readonly',
                    })
                    if native:
                        self.assertContains(response, 'Gmail read permission required')
                        self.assertFalse(GoogleLinkAttempt.objects.exists())
                    else:
                        self.assertRedirects(response, '/integrations?gmail=missing_read_permission',
                                             fetch_redirect_response=False)
                    self.assertEqual(EmailAccount.objects.count(), 1)
                    self.assertEqual(EmailAccount.objects.values().get(pk=existing.pk), original)
        profile.assert_not_called()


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
