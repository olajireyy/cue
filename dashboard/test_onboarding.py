from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from dashboard.models import EmailAccount, UserPreference


class OnboardingTests(TestCase):
    def register(self):
        response = self.client.post('/api/auth/register/', {
            'username': 'new-user', 'email': 'new@example.test',
            'password': 'test-password', 'full_name': 'New User',
        }, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()['user']['onboarding_completed'])
        return User.objects.get(username='new-user')

    def action(self, action):
        return self.client.post('/api/onboarding/', {'action': action}, content_type='application/json')

    def save_rules(self):
        response = self.client.post('/api/rules/', {
            'trigger_keywords': 'meeting, class', 'ignore_keywords': '',
            'default_reminder_tier': 'standard',
        }, content_type='application/json')
        self.assertEqual(response.status_code, 200)

    def test_existing_accounts_skip_setup_with_or_without_preferences(self):
        for has_prefs in (True, False):
            user = User.objects.create_user(username=f'existing-{has_prefs}')
            if has_prefs:
                UserPreference.objects.create(user=user)
            self.client.force_login(user)
            self.assertTrue(self.client.get('/api/auth/me/').json()['user']['onboarding_completed'])

    def test_manual_setup_requires_rules_and_persists_across_sessions(self):
        user = self.register()
        self.assertEqual(self.action('manual').status_code, 200)
        self.assertEqual(self.action('complete').status_code, 400)
        self.save_rules()
        self.assertTrue(self.action('complete').json()['onboarding_completed'])
        self.client.logout()
        response = self.client.post('/api/auth/login/', {
            'username': user.username, 'password': 'test-password',
        }, content_type='application/json')
        self.assertTrue(response.json()['user']['onboarding_completed'])
        self.assertTrue(self.client.get('/api/auth/me/').json()['user']['onboarding_completed'])

    def test_incomplete_setup_resumes_after_login(self):
        self.register()
        self.action('manual')
        self.client.logout()
        response = self.client.post('/api/auth/login/', {
            'username': 'new-user', 'password': 'test-password',
        }, content_type='application/json')
        self.assertFalse(response.json()['user']['onboarding_completed'])
        self.assertTrue(response.json()['user']['onboarding_manual'])

    def test_login_distinguishes_missing_account_from_wrong_password(self):
        User.objects.create_user(username='known-user', email='known@example.test', password='correct-password')
        missing = self.client.post('/api/auth/login/', {
            'username': 'missing@example.test', 'password': 'anything',
        }, content_type='application/json')
        wrong_password = self.client.post('/api/auth/login/', {
            'username': 'known@example.test', 'password': 'wrong-password',
        }, content_type='application/json')
        self.assertEqual(missing.json()['code'], 'account_not_found')
        self.assertEqual(missing.json()['error'], 'No account found. Sign up to continue.')
        self.assertEqual(wrong_password.json()['code'], 'invalid_password')
        self.assertEqual(wrong_password.json()['error'], 'Incorrect password.')

    @patch('dashboard.whatsapp_linking.get_whatsapp_status', return_value={'connected': False})
    def test_other_users_source_and_inactive_email_do_not_complete_setup(self, status):
        user = self.register()
        self.save_rules()
        other = User.objects.create_user(username='other')
        EmailAccount.objects.create(user=other, host='imap.example.test', email='other@example.test')
        account = EmailAccount.objects.create(user=user, host='imap.example.test', email=user.email, is_active=False)
        self.assertEqual(self.action('complete').status_code, 400)
        status.assert_called_with(user.pk)
        account.is_active = True
        account.save()
        self.assertTrue(self.action('complete').json()['onboarding_completed'])

    @patch('dashboard.whatsapp_linking.get_whatsapp_status', return_value={'connected': True})
    def test_whatsapp_source_can_complete_setup(self, status):
        user = self.register()
        self.save_rules()
        self.assertTrue(self.action('complete').json()['onboarding_completed'])
        status.assert_called_once_with(user.pk)

    def test_clearing_rules_removes_keywords_and_marks_reviewed(self):
        user = self.register()
        response = self.client.post('/api/rules/', {
            'trigger_keywords': '', 'ignore_keywords': '',
        }, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        prefs = UserPreference.objects.get(user=user)
        self.assertEqual(prefs.trigger_keywords, '')
        self.assertEqual(prefs.ignore_keywords, '')
        self.assertTrue(prefs.rules_reviewed)

    def test_detection_only_save_preserves_alarm_preferences(self):
        user = self.register()
        prefs = UserPreference.objects.get(user=user)
        prefs.reminder_minutes_before = 60
        prefs.auto_alarm = True
        prefs.sound_enabled = False
        prefs.default_reminder_tier = 'custom'
        prefs.default_custom_advance = '2_days'
        prefs.default_custom_same_day = '5_hours'
        prefs.save()
        response = self.client.post('/api/rules/', {
            'trigger_keywords': 'seminar', 'ignore_keywords': 'promo',
        }, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        prefs.refresh_from_db()
        self.assertEqual(prefs.trigger_keywords, 'seminar')
        self.assertEqual(prefs.reminder_minutes_before, 60)
        self.assertTrue(prefs.auto_alarm)
        self.assertFalse(prefs.sound_enabled)
        self.assertEqual(prefs.default_reminder_tier, 'custom')
        self.assertEqual(prefs.default_custom_advance, '2_days')
        self.assertEqual(prefs.default_custom_same_day, '5_hours')

    def test_settings_only_save_preserves_words_and_does_not_complete_rules_review(self):
        user = self.register()
        prefs = UserPreference.objects.get(user=user)
        prefs.trigger_keywords = 'lecture'
        prefs.ignore_keywords = 'advert'
        prefs.save()
        response = self.client.post('/api/rules/', {
            'auto_alarm': True, 'sound_enabled': False,
            'default_reminder_tier': 'custom', 'default_custom_advance': 'daily',
            'default_custom_same_day': 'none', 'reminder_minutes_before': 30,
        }, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        prefs.refresh_from_db()
        self.assertEqual((prefs.trigger_keywords, prefs.ignore_keywords), ('lecture', 'advert'))
        self.assertFalse(prefs.rules_reviewed)
        self.assertTrue(prefs.auto_alarm)
        self.assertFalse(prefs.sound_enabled)
        self.assertEqual(prefs.default_reminder_tier, 'custom')
        self.assertEqual(prefs.default_custom_advance, 'daily')
        self.assertEqual(prefs.default_custom_same_day, 'none')
        self.assertEqual(prefs.reminder_minutes_before, 30)

    def test_setup_requires_authentication_post_and_valid_action(self):
        self.assertEqual(self.action('manual').status_code, 401)
        self.register()
        self.assertEqual(self.client.get('/api/onboarding/').status_code, 405)
        self.assertEqual(self.action('skip-everything').status_code, 400)

    def test_manual_choice_is_scoped_to_current_account(self):
        self.register()
        other = User.objects.create_user(username='other')
        prefs = UserPreference.objects.create(user=other, onboarding_completed=False)
        self.action('manual')
        prefs.refresh_from_db()
        self.assertFalse(prefs.onboarding_manual)
        self.assertFalse(prefs.onboarding_completed)
