from datetime import datetime, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase

from dashboard.models import Alarm, Meeting, Message, UserPreference, _to_naive_dt


class ReminderApiTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user('owner', password='test-password')
        self.other = User.objects.create_user('other', password='test-password')
        self.meeting = Meeting.objects.create(
            user=self.owner, title='Defense rehearsal', source='direct',
            starts_at=(datetime.now() + timedelta(hours=1)).isoformat(),
            status='confirmed',
        )
        self.alarm = Alarm.objects.create(
            meeting=self.meeting,
            remind_at=(datetime.now() - timedelta(minutes=1)).isoformat(),
        )

    def test_health_reports_database_readiness(self):
        response = self.client.get('/api/health/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok', 'service': 'cue', 'database': 'up'})

    def test_private_endpoints_require_login(self):
        for url in ['/api/inbox/', '/api/history/', '/api/rules/',
                    '/api/email/accounts/', '/api/alarms/due/',
                    f'/api/alarms/snooze/{self.alarm.id}/']:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 401)

    def test_other_user_cannot_mutate_reminders(self):
        self.client.force_login(self.other)
        for url in [f'/api/inbox/confirm/{self.meeting.id}/',
                    f'/api/inbox/dismiss/{self.meeting.id}/',
                    f'/api/alarms/snooze/{self.alarm.id}/',
                    f'/api/alarms/dismiss/{self.alarm.id}/',
                    f'/api/alarms/toggle/{self.alarm.id}/']:
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url).status_code, 404)
        self.alarm.refresh_from_db()
        self.assertEqual(self.alarm.triggered, 0)

    def test_unowned_records_are_rejected_by_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Meeting.objects.create(title='Old CLI meeting', source='cli',
                                   starts_at=self.meeting.starts_at, status='pending')
        self.client.force_login(self.other)
        self.assertEqual(self.client.get('/api/inbox/').json()['meetings'], [])
        self.assertEqual(self.client.get('/api/alarms/due/').json()['due_alarms'], [])

    def test_list_pagination_keeps_older_records_available(self):
        self.client.force_login(self.owner)
        base_time = datetime.now() + timedelta(days=1)
        Meeting.objects.bulk_create([
            Meeting(user=self.owner, title=f'Pending {i}', source='direct',
                    starts_at=(base_time + timedelta(minutes=i)).isoformat(), status='pending')
            for i in range(52)
        ] + [
            Meeting(user=self.owner, title=f'Confirmed {i}', source='direct',
                    starts_at=(base_time + timedelta(minutes=i)).isoformat(), status='confirmed')
            for i in range(52)
        ])
        Message.objects.bulk_create([
            Message(user=self.owner, source='direct', body=f'Log {i}',
                    received_at=base_time.isoformat()) for i in range(52)
        ])
        for path, key, expected_total in [
            ('/api/inbox/', 'meetings', 52),
            ('/api/upcoming/', 'meetings', 53),
            ('/api/history/', 'messages', 52),
        ]:
            with self.subTest(path=path):
                first = self.client.get(path).json()
                second = self.client.get(f'{path}?offset=50').json()
                self.assertEqual(first['count'], expected_total)
                self.assertEqual(len(first[key]), 50)
                self.assertTrue(first['has_more'])
                self.assertEqual(len(second[key]), expected_total - 50)
                self.assertFalse(second['has_more'])
                self.assertFalse({item['id'] for item in first[key]} & {item['id'] for item in second[key]})

        first_inbox = self.client.get('/api/inbox/').json()['meetings']
        first_schedule = self.client.get('/api/upcoming/').json()['meetings']
        first_logs = self.client.get('/api/history/').json()['messages']
        Meeting.objects.create(user=self.owner, title='New arrival', source='direct',
                               starts_at=base_time.isoformat(), status='pending')
        Message.objects.create(user=self.owner, source='direct', body='New log',
                               received_at=base_time.isoformat())
        older_inbox = self.client.get(f'/api/inbox/?before={first_inbox[-1]["id"]}').json()['meetings']
        older_logs = self.client.get(f'/api/history/?before={first_logs[-1]["id"]}').json()['messages']
        older_review = self.client.get(f'/api/history/?filter=review&before={first_logs[-1]["id"]}').json()
        older_schedule = self.client.get(
            '/api/upcoming/', {'after_start': first_schedule[-1]['starts_at'],
                               'after_id': first_schedule[-1]['id']},
        ).json()['meetings']
        self.assertEqual(len(older_inbox), 2)
        self.assertEqual(len(older_logs), 2)
        self.assertEqual(older_review['count'], 53)
        self.assertEqual(len(older_review['messages']), 2)
        self.assertEqual(len(older_schedule), 3)

    def test_get_cannot_dismiss(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(f'/dismiss/{self.meeting.id}/').status_code, 405)
        self.meeting.refresh_from_db()
        self.assertEqual(self.meeting.status, 'confirmed')

    def test_polling_does_not_send_repeated_desktop_notifications(self):
        self.client.force_login(self.owner)
        with patch('dashboard.views.send_meeting_alert') as notify:
            for _ in range(2):
                alarms = self.client.get('/api/alarms/due/').json()['due_alarms']
                self.assertEqual([a['alarm_id'] for a in alarms], [self.alarm.id])
            notify.assert_not_called()

    def test_due_alarm_returns_saved_sound_preference(self):
        self.client.force_login(self.owner)
        UserPreference.objects.create(user=self.owner, sound_enabled=False)
        response = self.client.get('/api/alarms/due/').json()
        self.assertFalse(response['sound_enabled'])
        self.assertEqual([alarm['alarm_id'] for alarm in response['due_alarms']], [self.alarm.id])

    def test_snooze_then_dismiss(self):
        self.client.force_login(self.owner)
        response = self.client.post(f'/api/alarms/snooze/{self.alarm.id}/',
                                    {'minutes': 5}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get('/api/alarms/due/').json()['due_alarms'], [])
        self.client.post(f'/api/alarms/dismiss/{self.alarm.id}/')
        self.alarm.refresh_from_db()
        self.assertEqual(self.alarm.triggered, 1)

    def test_invalid_snooze_is_rejected_without_changes(self):
        self.client.force_login(self.owner)
        for value in [0, -1, 1441, 'later', 2.5, True, None]:
            with self.subTest(value=value):
                result = self.client.post(f'/api/alarms/snooze/{self.alarm.id}/',
                                          {'minutes': value}, content_type='application/json')
                self.assertEqual(result.status_code, 400)
        self.alarm.refresh_from_db()
        self.assertEqual(self.alarm.triggered, 0)

    def test_dismissed_meeting_does_not_alert(self):
        self.client.force_login(self.owner)
        self.client.post(f'/api/inbox/dismiss/{self.meeting.id}/')
        self.assertEqual(self.client.get('/api/alarms/due/').json()['due_alarms'], [])
        self.alarm.refresh_from_db()
        self.assertEqual(self.alarm.triggered, 1)

    def test_scan_creates_pending_then_confirm_creates_alarm(self):
        self.client.force_login(self.owner)
        UserPreference.objects.create(user=self.owner, trigger_keywords='defense', auto_alarm=False)
        from dashboard.services import local_now
        morning = local_now().replace(hour=9, minute=0, second=0, microsecond=0)
        from unittest.mock import patch
        with patch('dashboard.services.local_now', return_value=morning):
            response = self.client.post('/scan/message/',
                {'message_text': 'Defense tomorrow at 3pm', 'sender_name': 'Supervisor'},
                content_type='application/json')
            self.assertEqual(response.status_code, 200)
            created = Meeting.objects.get(id=response.json()['meetings'][0]['id'])
            self.assertEqual(created.user, self.owner)
            self.assertEqual(created.status, 'pending')
            self.assertEqual(created.alarms.count(), 0)
            for _ in range(2):
                response = self.client.post(f'/api/inbox/confirm/{created.id}/')
            self.assertEqual(created.alarms.filter(kind='alarm').count(), 1)
            self.assertEqual(created.alarms.count(), 5)

    def test_keyword_only_message_is_kept_without_invented_alarm(self):
        self.client.force_login(self.owner)
        UserPreference.objects.create(user=self.owner, trigger_keywords='defense', auto_alarm=True)
        response = self.client.post('/scan/message/',
            {'message_text': 'Important defense documents have arrived'},
            content_type='application/json')
        self.assertEqual(response.json()['extracted_count'], 0)
        self.assertEqual(Message.objects.filter(user=self.owner).count(), 1)

    def test_offset_is_converted_to_lagos_time(self):
        self.assertEqual(_to_naive_dt('2026-09-13T14:00:00Z'), datetime(2026, 9, 13, 15))
