import json
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.utils import timezone

from dashboard.models import Alarm, Meeting


class NativeAlarmActionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('device-owner', password='test-password')
        self.client.force_login(self.user)
        self.meeting = Meeting.objects.create(user=self.user, title='Device alarm', status='confirmed',
                                             starts_at=timezone.now() + timedelta(hours=1))
        self.alarm = Alarm.objects.create(meeting=self.meeting, remind_at=timezone.now())
        self.expected = int(self.alarm.remind_at.timestamp() * 1000)

    def action(self, action='snooze', **overrides):
        data = dict(alarm_id=self.alarm.pk, expected_at=self.expected,
                    target_at=self.expected + 300_000, action=action)
        data.update(overrides)
        return self.client.post('/api/native/alarm-action/', json.dumps(data), content_type='application/json')

    def test_snooze_replay_uses_original_absolute_time(self):
        self.assertTrue(self.action().json()['applied'])
        self.assertTrue(self.action().json()['applied'])
        self.alarm.refresh_from_db()
        self.assertEqual(int(self.alarm.remind_at.timestamp() * 1000), self.expected + 300_000)

    def test_offline_snooze_then_dismiss_replays_in_order(self):
        self.action()
        response = self.action('dismiss', expected_at=self.expected + 300_000)
        self.assertTrue(response.json()['applied'])
        self.alarm.refresh_from_db()
        self.assertTrue(self.alarm.triggered)
        # Retrying an earlier snooze must not resurrect a dismissed alarm.
        self.action()
        self.alarm.refresh_from_db()
        self.assertTrue(self.alarm.triggered)

    def test_changed_schedule_wins_over_old_device_action(self):
        self.alarm.remind_at += timedelta(minutes=20)
        self.alarm.save()
        self.assertFalse(self.action('dismiss').json()['applied'])
        self.assertFalse(self.action().json()['applied'])
        self.alarm.refresh_from_db()
        self.assertFalse(self.alarm.triggered)

    def test_cancelled_deleted_and_foreign_alarms_are_not_modified(self):
        self.meeting.status = 'dismissed'
        self.meeting.save()
        self.assertFalse(self.action().json()['applied'])
        other = User.objects.create_user('other-device')
        self.client.force_login(other)
        self.assertFalse(self.action('dismiss').json()['applied'])
        self.alarm.delete()
        self.assertFalse(self.action(alarm_id=99999).json()['applied'])

    def test_another_device_dismissal_is_not_undone(self):
        self.alarm.triggered = True
        self.alarm.save()
        self.assertFalse(self.action().json()['applied'])

    def test_invalid_values_and_get_rejected(self):
        for changes in ({'expected_at': True}, {'target_at': 'bad'}, {'target_at': self.expected},
                        {'action': 'delete'}, {'target_at': 999999999999999}):
            self.assertEqual(self.action(**changes).status_code, 400)
        self.assertEqual(self.client.get('/api/native/alarm-action/').status_code, 405)

    def test_authentication_and_csrf_required(self):
        secure = Client(enforce_csrf_checks=True)
        secure.force_login(self.user)
        self.assertEqual(secure.post('/api/native/alarm-action/', '{}', content_type='application/json').status_code, 403)
        self.client.logout()
        self.assertEqual(self.action().status_code, 401)

    def test_list_exposes_meeting_status_for_device_cancellation(self):
        self.assertEqual(self.client.get('/api/alarms/').json()['alarms'][0]['meeting_status'], 'confirmed')
