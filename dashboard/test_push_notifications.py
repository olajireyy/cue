from datetime import datetime, timedelta
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from io import StringIO

from django.contrib.auth.models import User
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.core.management import call_command, CommandError
from requests.exceptions import Timeout

from dashboard.models import Alarm, Meeting, PushSubscription, UserPreference
from dashboard.push_notifications import dispatch_due_pushes, get_vapid_config, send_push, send_test_pushes


@override_settings(VAPID_PRIVATE_KEY='test-private', VAPID_PUBLIC_KEY='test-public')
class PushNotificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('push-owner', password='password')
        self.other = User.objects.create_user('push-other', password='password')
        self.subscription_data = {
            'endpoint': 'https://push.example.test/device-one',
            'keys': {'p256dh': 'public-encryption-key', 'auth': 'auth-secret'},
        }

    def test_push_endpoints_require_login_and_post(self):
        self.assertEqual(self.client.get('/api/push/config/').status_code, 401)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get('/api/push/subscribe/').status_code, 405)
        self.assertEqual(self.client.get('/api/push/test/').status_code, 405)

    def test_subscribe_and_unsubscribe_are_scoped_to_user(self):
        self.client.force_login(self.user)
        response = self.client.post('/api/push/subscribe/', self.subscription_data,
                                    content_type='application/json')
        self.assertEqual(response.status_code, 200)
        subscription = PushSubscription.objects.get(endpoint=self.subscription_data['endpoint'])
        self.assertEqual(subscription.user, self.user)

        self.client.force_login(self.other)
        self.client.post('/api/push/unsubscribe/', {'endpoint': subscription.endpoint},
                         content_type='application/json')
        self.assertTrue(PushSubscription.objects.filter(pk=subscription.pk).exists())

        self.client.force_login(self.user)
        self.client.post('/api/push/unsubscribe/', {'endpoint': subscription.endpoint},
                         content_type='application/json')
        self.assertFalse(PushSubscription.objects.filter(pk=subscription.pk).exists())

    def test_invalid_subscription_is_rejected(self):
        self.client.force_login(self.user)
        response = self.client.post('/api/push/subscribe/', {
            'endpoint': 'http://not-secure.test', 'keys': {},
        }, content_type='application/json')
        self.assertEqual(response.status_code, 400)

    def test_real_browser_csrf_flow(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.user)
        config = browser.get('/api/push/config/').json()
        self.assertEqual(browser.post('/api/push/subscribe/', self.subscription_data,
                                      content_type='application/json').status_code, 403)
        response = browser.post('/api/push/subscribe/', self.subscription_data,
                                content_type='application/json', HTTP_X_CSRFTOKEN=config['csrf_token'])
        self.assertEqual(response.status_code, 200)
        with patch('dashboard.push_notifications.send_test_pushes', return_value=1):
            self.assertEqual(browser.post('/api/push/test/', HTTP_X_CSRFTOKEN=config['csrf_token']).status_code, 200)
        self.assertEqual(browser.post('/api/push/unsubscribe/', {'endpoint': self.subscription_data['endpoint']},
                                     content_type='application/json', HTTP_X_CSRFTOKEN=config['csrf_token']).status_code, 200)

    @patch('dashboard.push_notifications.send_push', return_value=True)
    def test_test_notification_only_targets_this_users_requested_device(self, deliver):
        own = PushSubscription.objects.create(user=self.user, endpoint='https://push.example.test/own', p256dh='key', auth='auth')
        other_device = PushSubscription.objects.create(user=self.user, endpoint='https://push.example.test/second', p256dh='key', auth='auth')
        foreign = PushSubscription.objects.create(user=self.other, endpoint='https://push.example.test/foreign', p256dh='key', auth='auth')
        self.assertEqual(send_test_pushes(self.user, endpoint=own.endpoint), 1)
        self.assertEqual(deliver.call_args.args[0].pk, own.pk)
        self.assertEqual(send_test_pushes(self.user, endpoint=foreign.endpoint), 0)
        self.assertEqual(deliver.call_count, 1)
        self.assertNotEqual(own.pk, other_device.pk)

    def test_logout_removes_only_current_users_current_device(self):
        self.client.force_login(self.user)
        for owner, suffix in ((self.user, 'current'), (self.user, 'second'), (self.other, 'foreign')):
            PushSubscription.objects.create(user=owner, endpoint=f'https://push.example.test/{suffix}', p256dh='key', auth='auth')
        self.client.post('/api/auth/logout/', {'push_endpoint': 'https://push.example.test/current'}, content_type='application/json')
        self.assertEqual(PushSubscription.objects.count(), 2)
        self.assertFalse(PushSubscription.objects.filter(endpoint='https://push.example.test/current').exists())

    @patch('dashboard.push_notifications.webpush', side_effect=Timeout())
    def test_delivery_timeout_keeps_subscription_for_retry(self, webpush):
        subscription = PushSubscription.objects.create(user=self.user, endpoint='https://push.example.test/own', p256dh='key', auth='auth')
        self.assertFalse(send_push(subscription, '{}'))
        subscription.refresh_from_db()
        self.assertTrue(subscription.is_active)
        self.assertEqual(subscription.failure_count, 1)

    @override_settings(DEBUG=False, VAPID_PRIVATE_KEY='', VAPID_PUBLIC_KEY='')
    def test_missing_production_keys_report_unavailable(self):
        self.client.force_login(self.user)
        self.assertFalse(self.client.get('/api/push/config/').json()['supported'])
        self.assertEqual(self.client.post('/api/push/test/').status_code, 503)

    @patch('dashboard.push_notifications.send_push', return_value=True)
    def test_due_alarm_is_sent_to_every_device_only_once(self, send_push):
        meeting = Meeting.objects.create(
            user=self.user, title='Project defense', source='direct', status='confirmed',
            starts_at=(datetime.now() + timedelta(minutes=30)).isoformat(),
        )
        alarm = Alarm.objects.create(
            meeting=meeting, remind_at=(datetime.now() - timedelta(seconds=5)).isoformat(),
        )
        for index in range(2):
            PushSubscription.objects.create(
                user=self.user, endpoint=f'https://push.example.test/{index}',
                p256dh=f'key-{index}', auth=f'auth-{index}',
            )

        self.assertEqual(dispatch_due_pushes(), 1)
        self.assertEqual(send_push.call_count, 2)
        alarm.refresh_from_db()
        self.assertIsNotNone(alarm.push_sent_at)

        self.assertEqual(dispatch_due_pushes(), 0)
        self.assertEqual(send_push.call_count, 2)

    def test_push_test_reports_delivery(self):
        self.client.force_login(self.user)
        with patch('dashboard.push_notifications.send_test_pushes', return_value=1):
            response = self.client.post('/api/push/test/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['sent_count'], 1)

    def test_alarm_preferences_are_saved_and_used_by_push(self):
        self.client.force_login(self.user)
        response = self.client.post('/api/rules/', {
            'alarm_sound': 'soft', 'snooze_minutes': 15,
            'repeat_chime': False, 'immersive_alarm': True,
            'sound_enabled': True,
        }, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        pref = UserPreference.objects.get(user=self.user)
        self.assertEqual(pref.alarm_sound, 'soft')
        self.assertEqual(pref.snooze_minutes, 15)
        self.assertFalse(pref.repeat_chime)
        self.assertEqual(self.client.get('/api/rules/').json()['snooze_minutes'], 15)

        meeting = Meeting.objects.create(
            user=self.user, title='Review', source='direct', status='confirmed',
            starts_at=(datetime.now() + timedelta(minutes=30)).isoformat(),
        )
        Alarm.objects.create(meeting=meeting, remind_at=(datetime.now() - timedelta(seconds=5)).isoformat())
        PushSubscription.objects.create(user=self.user, endpoint='https://push.example.test/device', p256dh='key', auth='auth')
        with patch('dashboard.push_notifications.send_push', return_value=True) as send_push:
            self.assertEqual(dispatch_due_pushes(), 1)
        self.assertEqual(__import__('json').loads(send_push.call_args.args[1])['snooze_minutes'], 15)

    def test_invalid_alarm_preferences_are_rejected(self):
        self.client.force_login(self.user)
        response = self.client.post('/api/rules/', {
            'alarm_sound': 'unknown', 'snooze_minutes': 5,
        }, content_type='application/json')
        self.assertEqual(response.status_code, 400)


class PushKeyTests(SimpleTestCase):
    @override_settings(DEBUG=False, VAPID_PRIVATE_KEY='', VAPID_PUBLIC_KEY='')
    @patch('dashboard.push_notifications._local_vapid_paths')
    def test_production_never_uses_ephemeral_keys(self, paths):
        self.assertEqual(get_vapid_config(create=True), (None, None))
        paths.assert_not_called()

    def test_generated_keys_are_compatible_and_never_overwritten_or_logged(self):
        from py_vapid import Vapid
        from cryptography.hazmat.primitives import serialization
        import base64
        with TemporaryDirectory() as directory, override_settings(BASE_DIR=Path(directory)):
            output = StringIO()
            call_command('cue_push_keys', stdout=output)
            target = Path(directory) / '.cue-secrets' / 'render-push.env'
            values = dict(line.split('=', 1) for line in target.read_text().splitlines())
            private = values['CUE_VAPID_PRIVATE_KEY']
            public = values['CUE_VAPID_PUBLIC_KEY']
            point = Vapid.from_string(private).public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
            self.assertEqual(base64.urlsafe_b64encode(point).rstrip(b'=').decode(), public)
            self.assertNotIn(private, output.getvalue())
            with self.assertRaises(CommandError):
                call_command('cue_push_keys', stdout=output)
            self.assertIn(private, target.read_text())
