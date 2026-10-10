import json
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.utils import timezone

from dashboard.models import Alarm, Meeting, MeetingNotification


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

    def test_offline_dismissal_wins_even_when_other_device_snooze_syncs_first(self):
        target = self.expected + 300_000
        self.assertTrue(self.action('snooze', target_at=target).json()['applied'])
        self.assertTrue(self.action('dismiss', target_at=self.expected).json()['applied'])
        self.alarm.refresh_from_db()
        self.assertTrue(self.alarm.triggered)
        self.assertFalse(self.action('snooze', target_at=target).json()['applied'])
        self.assertEqual(self.client.get('/api/native/alarm-state/').json()['alarms'], [])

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

    def test_status_changes_and_two_automatic_retries(self):
        expected = self.expected
        for count in (1, 2):
            target = expected + 300_000
            self.assertTrue(self.action('auto_snooze', expected_at=expected, target_at=target).json()['applied'])
            self.assertTrue(self.action('auto_snooze', expected_at=expected, target_at=target).json()['applied'])
            self.alarm.refresh_from_db()
            self.assertEqual(self.alarm.automatic_snooze_count, count)
            self.assertEqual(self.alarm.status_label, 'snoozed')
            expected = target
        self.assertFalse(self.action('auto_snooze', expected_at=expected, target_at=expected+300_000).json()['applied'])
        self.assertTrue(self.action('missed', expected_at=expected, target_at=expected).json()['applied'])
        self.alarm.refresh_from_db()
        self.assertEqual(self.alarm.status_label, 'missed')

    def test_dismiss_status_is_shared_between_clients(self):
        self.action('dismiss')
        other = Client()
        other.force_login(self.user)
        self.assertEqual(other.get('/api/alarms/').json()['alarms'][0]['alarm_status'], 'dismissed')
        self.assertEqual(other.get('/api/native/alarm-state/').json()['alarms'], [])
        self.assertEqual(other.get('/api/alarms/due/').status_code, 200)

    def test_snapshot_owner_and_account_isolation(self):
        other = User.objects.create_user('snapshot-other')
        foreign = Meeting.objects.create(user=other, title='Private', status='confirmed', starts_at=timezone.now())
        Alarm.objects.create(meeting=foreign, remind_at=timezone.now())
        state = self.client.get('/api/native/alarm-state/').json()
        self.assertEqual(state['owner'], self.user.pk)
        self.assertEqual([row['id'] for row in state['alarms']], [self.alarm.pk])
        self.assertEqual(self.client.get(f'/api/upcoming/?meeting_id={self.meeting.pk}').json()['meetings'][0]['id'], self.meeting.pk)
        self.assertEqual(self.client.get(f'/api/upcoming/?meeting_id={foreign.pk}').json()['meetings'], [])
        self.client.logout()
        self.assertEqual(self.client.get('/api/native/alarm-state/').status_code, 401)

    def test_snapshot_carries_bounded_message_context_for_offline_details(self):
        self.meeting.original_message = 'Please meet in the laboratory. ' * 50
        self.meeting.location = 'Science building'
        self.meeting.save(update_fields=['original_message', 'location'])
        row = self.client.get('/api/native/alarm-state/').json()['alarms'][0]
        self.assertEqual(row['location'], 'Science building')
        self.assertTrue(row['details'].startswith('Please meet in the laboratory.'))
        self.assertTrue(row['details'].endswith('…'))
        self.assertLessEqual(len(row['details']), 421)
        self.assertNotEqual(row['body'], row['details'])

    def test_snapshot_previews_new_actionable_item_without_full_message(self):
        pending = Meeting.objects.create(user=self.user, title='Interview with Ayo', status='pending',
                                         starts_at=timezone.now() + timedelta(days=1),
                                         original_message='Interview details: please bring your portfolio. ' * 10)
        notice = MeetingNotification.objects.create(meeting=pending, kind='detected')
        state = self.client.get('/api/native/alarm-state/').json()
        self.assertIn(notice.pk, state['active_notifications'])
        preview = state['notification_previews'][0]
        self.assertEqual(preview['title'], 'Detected · Interview with Ayo')
        self.assertIn('Interview details: please bring your portfolio.', preview['body'])
        self.assertIn('Approve to set an alarm.', preview['body'])
        self.assertLessEqual(len(preview['body']), 280)
        self.assertEqual(preview['url'], f'/inbox?meeting={pending.pk}')

    def test_past_due_alarms_are_suppressed_on_reconnect(self):
        # When a device reconnects after being disconnected/offline, alarms whose
        # scheduled time has already passed (> 2 minutes ago) must not ring.
        past_meeting = Meeting.objects.create(user=self.user, title='Passed standup', status='confirmed',
                                             starts_at=timezone.now() - timedelta(minutes=10))
        past_alarm = Alarm.objects.create(meeting=past_meeting, remind_at=timezone.now() - timedelta(minutes=5))
        
        # Native alarm snapshot must not include the past-due alarm to ring
        state = self.client.get('/api/native/alarm-state/').json()
        alarm_ids = [a['id'] for a in state['alarms']]
        self.assertNotIn(past_alarm.pk, alarm_ids)
        self.assertIn(self.alarm.pk, alarm_ids)

        # The passed alarm is resolved/marked triggered so it won't ring later
        past_alarm.refresh_from_db()
        self.assertTrue(past_alarm.triggered)

        # Web due alarms endpoint also suppresses the passed alarm
        due = self.client.get('/api/alarms/due/').json()
        due_ids = [a['alarm_id'] for a in due['due_alarms']]
        self.assertNotIn(past_alarm.pk, due_ids)
