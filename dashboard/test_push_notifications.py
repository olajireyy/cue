from datetime import datetime, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from dashboard.models import Alarm, Meeting, PushSubscription, UserPreference
from dashboard.push_notifications import dispatch_due_pushes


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
