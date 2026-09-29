import json
from datetime import datetime, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from dashboard.models import Alarm, Meeting, NativePushDevice
from dashboard.native_push import dispatch_due_native_pushes


class NativePushTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('native-owner', password='password')
        self.other = User.objects.create_user('other-owner', password='password')
        self.client.force_login(self.user)
        meeting = Meeting.objects.create(
            user=self.user, title='Team review', source='direct', status='confirmed',
            starts_at=(datetime.now() + timedelta(minutes=30)).isoformat(),
        )
        self.alarm = Alarm.objects.create(
            meeting=meeting, remind_at=(datetime.now() - timedelta(seconds=5)).isoformat(),
        )
        self.token = 'a' * 64

    def post(self, path, data):
        return self.client.post(path, json.dumps(data), content_type='application/json')

    def test_registration_requires_owner_and_valid_token(self):
        self.assertEqual(self.post('/api/native/register/', {'platform': 'ios', 'token': 'bad'}).status_code, 400)
        self.assertEqual(self.post('/api/native/register/', {'platform': 'ios', 'token': self.token}).status_code, 200)
        self.assertEqual(NativePushDevice.objects.get(token=self.token).user, self.user)
        self.client.logout()
        self.assertEqual(self.post('/api/native/register/', {'platform': 'ios', 'token': self.token}).status_code, 401)

    def test_scheduled_alarm_is_not_sent_remotely(self):
        self.post('/api/native/register/', {'platform': 'ios', 'token': self.token})
        response = self.post('/api/native/sync/', {'token': self.token, 'scheduled_alarms': {str(self.alarm.pk): self.alarm.remind_at}})
        self.assertEqual(response.json()['scheduled_count'], 1)
        with patch('dashboard.native_push.send_native_push') as send:
            self.assertEqual(dispatch_due_native_pushes(), 0)
            send.assert_not_called()

    def test_android_scheduled_alarm_gets_full_screen_remote_copy(self):
        self.alarm.refresh_from_db()
        NativePushDevice.objects.create(
            user=self.user,
            platform='android',
            token=self.token,
            scheduled_alarms={str(self.alarm.pk): self.alarm.remind_at.isoformat()},
        )
        with patch('dashboard.native_push.send_native_push', return_value=True) as send:
            self.assertEqual(dispatch_due_native_pushes(), 1)
            send.assert_called_once()

    def test_unscheduled_alarm_sent_once_and_snooze_resets_delivery(self):
        self.post('/api/native/register/', {'platform': 'ios', 'token': self.token})
        with patch('dashboard.native_push.send_native_push', return_value=True) as send:
            self.assertEqual(dispatch_due_native_pushes(), 1)
            self.assertEqual(dispatch_due_native_pushes(), 0)
            send.assert_called_once()
        self.assertEqual(self.post(f'/api/alarms/snooze/{self.alarm.pk}/', {'minutes': 5}).status_code, 200)
        self.alarm.refresh_from_db()
        self.assertIsNone(self.alarm.native_sent_at)

    def test_sync_cannot_claim_another_users_alarm(self):
        other_meeting = Meeting.objects.create(user=self.other, title='Private', source='direct', status='confirmed', starts_at=datetime.now().isoformat())
        other_alarm = Alarm.objects.create(meeting=other_meeting, remind_at=datetime.now().isoformat())
        self.post('/api/native/register/', {'platform': 'ios', 'token': self.token})
        response = self.post('/api/native/sync/', {'token': self.token, 'scheduled_alarms': {str(other_alarm.pk): other_alarm.remind_at}})
        self.assertEqual(response.json()['scheduled_count'], 0)
