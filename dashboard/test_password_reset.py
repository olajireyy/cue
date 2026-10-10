import re
from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase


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
        self.assertIn('invalid or has expired', response.json()['error'])
