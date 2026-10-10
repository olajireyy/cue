import json
import re
from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, SimpleTestCase



class PasswordResetTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='resetuser',
            email='resetuser@example.com',
            password='InitialPassword123!',
            first_name='Reset',
            last_name='Tester',
        )

    def test_password_reset_request_sends_email(self):
        response = self.client.post('/api/auth/password-reset/', {
            'email': 'resetuser@example.com',
        }, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('Password reset link has been sent', data['message'])


        self.assertEqual(len(mail.outbox), 1)
        sent_email = mail.outbox[0]
        self.assertIn('resetuser@example.com', sent_email.to)
        self.assertEqual(sent_email.subject, 'Reset your Cue password')
        self.assertIn('/reset-password?uid=', sent_email.body)

        # Extract uid and token from email
        match = re.search(r'uid=([A-Za-z0-9_-]+)&token=([A-Za-z0-9_-]+)', sent_email.body)
        self.assertIsNotNone(match)
        uid, token = match.group(1), match.group(2)

        # Verify token is valid
        verify_resp = self.client.post('/api/auth/password-reset/verify/', {
            'uid': uid,
            'token': token,
        }, content_type='application/json')
        self.assertEqual(verify_resp.status_code, 200)
        self.assertTrue(verify_resp.json()['valid'])
        self.assertEqual(verify_resp.json()['username'], 'resetuser')

    def test_password_reset_request_by_username(self):
        response = self.client.post('/api/auth/password-reset/', {
            'email': 'resetuser',
        }, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('resetuser@example.com', mail.outbox[0].to)

    def test_password_reset_nonexistent_account_returns_404(self):
        response = self.client.post('/api/auth/password-reset/', {
            'email': 'nonexistent@example.com',
        }, content_type='application/json')
        self.assertEqual(response.status_code, 404)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('No account found', data['error'])
        self.assertEqual(len(mail.outbox), 0)

    def test_password_reset_status_endpoint(self):
        response = self.client.get('/api/auth/password-reset/status/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('configured', data)
        self.assertIn('backend', data)


    def test_password_reset_empty_input_returns_400(self):
        response = self.client.post('/api/auth/password-reset/', {
            'email': '',
        }, content_type='application/json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    def test_password_reset_confirm_updates_password_and_invalidates_token(self):
        self.client.post('/api/auth/password-reset/', {
            'email': 'resetuser@example.com',
        }, content_type='application/json')
        sent_email = mail.outbox[0]
        match = re.search(r'uid=([A-Za-z0-9_-]+)&token=([A-Za-z0-9_-]+)', sent_email.body)
        uid, token = match.group(1), match.group(2)

        # Confirm new password
        confirm_resp = self.client.post('/api/auth/password-reset/confirm/', {
            'uid': uid,
            'token': token,
            'new_password': 'NewSecurePassword456!',
        }, content_type='application/json')
        self.assertEqual(confirm_resp.status_code, 200)
        self.assertTrue(confirm_resp.json()['success'])

        # Verify old password no longer works
        old_login = self.client.post('/api/auth/login/', {
            'username': 'resetuser',
            'password': 'InitialPassword123!',
        }, content_type='application/json')
        self.assertEqual(old_login.status_code, 400)

        # Verify new password works
        new_login = self.client.post('/api/auth/login/', {
            'username': 'resetuser',
            'password': 'NewSecurePassword456!',
        }, content_type='application/json')
        self.assertEqual(new_login.status_code, 200)
        self.assertTrue(new_login.json()['success'])

        # Verify token replay fails
        replay_resp = self.client.post('/api/auth/password-reset/confirm/', {
            'uid': uid,
            'token': token,
            'new_password': 'AnotherPassword789!',
        }, content_type='application/json')
        self.assertEqual(replay_resp.status_code, 400)
        self.assertIn('invalid or has expired', replay_resp.json()['error'])

        # Verify verify endpoint now reports invalid
        verify_resp = self.client.post('/api/auth/password-reset/verify/', {
            'uid': uid,
            'token': token,
        }, content_type='application/json')
        self.assertEqual(verify_resp.status_code, 400)
        self.assertFalse(verify_resp.json()['valid'])

    def test_password_reset_confirm_invalid_uid_or_token_fails(self):
        response = self.client.post('/api/auth/password-reset/confirm/', {
            'uid': 'invalid-uid',
            'token': 'invalid-token',
            'new_password': 'SomeNewPassword123!',
        }, content_type='application/json')
        self.assertEqual(response.status_code, 400)

class HttpEmailBackendTests(SimpleTestCase):
    databases = []

    def test_http_email_backend_resend_dispatch(self):
        from unittest.mock import patch, MagicMock
        from django.core.mail import EmailMultiAlternatives
        from dashboard.email_backend import HttpEmailBackend

        backend = HttpEmailBackend()
        backend.resend_api_key = 're_test_12345'

        msg = EmailMultiAlternatives(
            subject='Test Subject',
            body='Plain body',
            from_email='Cue <noreply@cue.app>',
            to=['target@example.com'],
        )
        msg.attach_alternative('<p>HTML body</p>', 'text/html')

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {'id': 'msg_123'}

        with patch('httpx.post', return_value=mock_resp) as mock_post:
            sent = backend.send_messages([msg])
            self.assertEqual(sent, 1)
            mock_post.assert_called_once()
            args, kwargs = mock_post.call_args
            self.assertEqual(args[0], 'https://api.resend.com/emails')
            self.assertEqual(kwargs['headers']['Authorization'], 'Bearer re_test_12345')
            json_body = kwargs['json']
            self.assertEqual(json_body['to'], ['target@example.com'])
            self.assertEqual(json_body['subject'], 'Test Subject')
            self.assertEqual(json_body['html'], '<p>HTML body</p>')

    def test_http_email_backend_error_surfaces_message(self):
        from unittest.mock import patch, MagicMock
        from django.core.mail import EmailMessage
        from dashboard.email_backend import HttpEmailBackend

        backend = HttpEmailBackend(fail_silently=False)
        backend.resend_api_key = 're_invalid'

        msg = EmailMessage(
            subject='Subject',
            body='Body',
            from_email='Cue <noreply@cue.app>',
            to=['target@example.com'],
        )

        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_resp.json.return_value = {'message': 'Invalid API Key'}
        mock_resp.text = '{"message": "Invalid API Key"}'

        with patch('httpx.post', return_value=mock_resp):
            with self.assertRaises(RuntimeError) as ctx:
                backend.send_messages([msg])
            self.assertIn('Invalid API Key', str(ctx.exception))

    def test_http_email_backend_brevo_dispatch(self):
        from unittest.mock import patch, MagicMock
        from django.core.mail import EmailMultiAlternatives
        from dashboard.email_backend import HttpEmailBackend

        backend = HttpEmailBackend()
        backend.brevo_api_key = 'xkeysib-test12345'

        msg = EmailMultiAlternatives(
            subject='Brevo Test Subject',
            body='Plain body content',
            from_email='Cue <cue.mails.cue@gmail.com>',
            to=['recipient@example.com'],
        )
        msg.attach_alternative('<p>HTML body</p>', 'text/html')

        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {'messageId': '<202610101900.test@smtp-relay.mailin.fr>'}

        with patch('httpx.post', return_value=mock_resp) as mock_post:
            sent = backend.send_messages([msg])
            self.assertEqual(sent, 1)
            mock_post.assert_called_once()
            args, kwargs = mock_post.call_args
            self.assertEqual(args[0], 'https://api.brevo.com/v3/smtp/email')
            self.assertEqual(kwargs['headers']['api-key'], 'xkeysib-test12345')
            json_body = kwargs['json']
            self.assertEqual(json_body['to'], [{'email': 'recipient@example.com'}])
            self.assertEqual(json_body['subject'], 'Brevo Test Subject')
            self.assertEqual(json_body['htmlContent'], '<p>HTML body</p>')
            self.assertEqual(json_body['textContent'], 'Plain body content')
            self.assertEqual(json_body['sender'], {'name': 'Cue', 'email': 'cue.mails.cue@gmail.com'})

    def test_resolve_frontend_url_prefers_origin_or_host(self):
        from django.test import RequestFactory
        from dashboard.views import _resolve_frontend_url
        factory = RequestFactory()

        # Origin header supplied by frontend (e.g. https://cue-nb8t.onrender.com)
        req1 = factory.post('/api/auth/password-reset/', HTTP_ORIGIN='https://cue-nb8t.onrender.com')
        self.assertEqual(_resolve_frontend_url(req1), 'https://cue-nb8t.onrender.com')

        # Referer header supplied by browser
        req2 = factory.post('/api/auth/password-reset/', HTTP_REFERER='https://cue-nb8t.onrender.com/forgot-password')
        self.assertEqual(_resolve_frontend_url(req2), 'https://cue-nb8t.onrender.com')

        # Host header matching secure proxy
        req3 = factory.post('/api/auth/password-reset/', HTTP_HOST='cue-nb8t.onrender.com', HTTP_X_FORWARDED_PROTO='https')
        self.assertEqual(_resolve_frontend_url(req3), 'https://cue-nb8t.onrender.com')


class ChangePasswordTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='change_pwd_user', password='OldPassword123!')

    def test_change_password_success(self):
        self.client.force_login(self.user)
        response = self.client.post('/api/auth/change-password/', data=json.dumps({
            'current_password': 'OldPassword123!',
            'new_password': 'NewSecurePassword456!',
        }), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get('success'))

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NewSecurePassword456!'))
        self.assertFalse(self.user.check_password('OldPassword123!'))

    def test_change_password_wrong_current_password(self):
        self.client.force_login(self.user)
        response = self.client.post('/api/auth/change-password/', data=json.dumps({
            'current_password': 'WrongPassword999!',
            'new_password': 'NewSecurePassword456!',
        }), content_type='application/json')
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data.get('success'))
        self.assertIn('Current password is incorrect', data.get('error'))

    def test_change_password_requires_authentication(self):
        response = self.client.post('/api/auth/change-password/', data=json.dumps({
            'current_password': 'OldPassword123!',
            'new_password': 'NewSecurePassword456!',
        }), content_type='application/json')
        self.assertEqual(response.status_code, 401)



