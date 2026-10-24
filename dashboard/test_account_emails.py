from unittest.mock import patch

from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.db import transaction
from django.test import TestCase, override_settings
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from dashboard.account_emails import notify_account_event


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
                   CUE_ACCOUNT_EMAILS_ENABLED=True)
class AccountEmailTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('alice', 'alice@example.test', 'InitialPassword123!',
                                             first_name='<img src=x onerror=alert(1)>')

    def post(self, path, data):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(path, data, content_type='application/json')

    def test_registration_sends_one_welcome_not_a_login_notice(self):
        response = self.post('/api/auth/register/', {
            'username': 'newbie', 'email': 'new@example.test', 'password': 'InitialPassword123!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Welcome to Cue', mail.outbox[0].subject)
        self.assertEqual(mail.outbox[0].to, ['new@example.test'])

    def test_failed_registration_does_not_send(self):
        response = self.post('/api/auth/register/', {
            'username': self.user.username, 'email': 'new@example.test', 'password': 'InitialPassword123!',
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    def test_login_notice_is_safe_and_session_reads_do_not_send_again(self):
        response = self.post('/api/auth/login/', {
            'username': self.user.email, 'password': 'InitialPassword123!',
        })
        self.assertEqual(response.status_code, 200)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.get('/api/auth/me/').status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.subject, 'New sign-in to your Cue account')
        self.assertEqual(message.to, [self.user.email])
        self.assertIn('UTC', message.body)
        self.assertNotIn('InitialPassword123!', message.body)
        self.assertNotIn('<img', message.alternatives[0][0])
        self.assertIn('&lt;img', message.alternatives[0][0])

    def test_failed_login_does_not_send(self):
        response = self.post('/api/auth/login/', {'username': self.user.username, 'password': 'wrong'})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    def test_password_change_sends_notice_and_keeps_current_session(self):
        self.client.force_login(self.user)
        response = self.post('/api/auth/change-password/', {
            'current_password': 'InitialPassword123!', 'new_password': 'NextSecurePassword987!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get('/api/auth/me/').status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, 'Your Cue password was changed')
        self.assertNotIn('NextSecurePassword987!', mail.outbox[0].body)

    def test_rejected_password_changes_do_not_send(self):
        self.client.force_login(self.user)
        for password in ['wrong', 'InitialPassword123!']:
            response = self.post('/api/auth/change-password/', {
                'current_password': password, 'new_password': '123',
            })
            self.assertEqual(response.status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    def test_reset_confirmation_sends_once_and_token_reuse_does_not_send(self):
        token = default_token_generator.make_token(self.user)
        data = {'uid': urlsafe_base64_encode(force_bytes(self.user.pk)), 'token': token,
                'new_password': 'NextSecurePassword987!'}
        self.assertEqual(self.post('/api/auth/password-reset/confirm/', data).status_code, 200)
        self.assertEqual(self.post('/api/auth/password-reset/confirm/', data).status_code, 400)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, 'Your Cue password was reset')
        self.assertNotIn(token, mail.outbox[0].body)

    def test_delivery_failure_does_not_undo_password_change(self):
        self.client.force_login(self.user)
        with patch('dashboard.account_emails.send_mail', side_effect=RuntimeError('private provider data')):
            with self.assertLogs('dashboard.account_emails', level='WARNING') as logs:
                response = self.post('/api/auth/change-password/', {
                    'current_password': 'InitialPassword123!', 'new_password': 'NextSecurePassword987!',
                })
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NextSecurePassword987!'))
        self.assertNotIn('private provider data', ''.join(logs.output))

    def test_delivery_failure_does_not_block_registration_or_login(self):
        with patch('dashboard.account_emails.send_mail', side_effect=TimeoutError):
            with self.assertLogs('dashboard.account_emails', level='WARNING'):
                response = self.post('/api/auth/register/', {
                    'username': 'newbie', 'email': 'new@example.test', 'password': 'InitialPassword123!',
                })
                self.assertEqual(response.status_code, 200)
                self.assertEqual(self.client.get('/api/auth/me/').status_code, 200)
                self.client.logout()
                response = self.post('/api/auth/login/', {
                    'username': 'newbie', 'password': 'InitialPassword123!',
                })
                self.assertEqual(response.status_code, 200)
                self.assertEqual(self.client.get('/api/auth/me/').status_code, 200)

    def test_delivery_failure_does_not_undo_reset(self):
        token = default_token_generator.make_token(self.user)
        with patch('dashboard.account_emails.send_mail', side_effect=TimeoutError):
            with self.assertLogs('dashboard.account_emails', level='WARNING'):
                response = self.post('/api/auth/password-reset/confirm/', {
                    'uid': urlsafe_base64_encode(force_bytes(self.user.pk)), 'token': token,
                    'new_password': 'NextSecurePassword987!',
                })
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NextSecurePassword987!'))

    def test_send_waits_for_commit_and_rollback_discards_notice(self):
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            try:
                with transaction.atomic():
                    notify_account_event(self.user, 'created')
                    self.assertEqual(len(mail.outbox), 0)
                    raise ValueError('rollback')
            except ValueError:
                pass
        self.assertEqual(callbacks, [])
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(CUE_ACCOUNT_EMAILS_ENABLED=False)
    def test_disabled_notices_do_not_send(self):
        with self.captureOnCommitCallbacks(execute=True):
            notify_account_event(self.user, 'login')
        self.assertEqual(len(mail.outbox), 0)

    def test_missing_email_does_not_send(self):
        self.user.email = ''
        with self.captureOnCommitCallbacks(execute=True):
            notify_account_event(self.user, 'login')
        self.assertEqual(len(mail.outbox), 0)
