from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from dashboard.models import Meeting, Alarm

class ScheduleStateTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('schedule-state')
        self.client.force_login(self.user)
        self.now = timezone.now()

    def meeting(self, hours=1, **alarm):
        m = Meeting.objects.create(user=self.user, title='Example', status='confirmed', starts_at=self.now + timedelta(hours=hours))
        if alarm:
            Alarm.objects.create(meeting=m, remind_at=alarm.pop('remind_at', self.now + timedelta(minutes=10)), **alarm)
        return m

    def test_active_filter_applies_before_first_page(self):
        for _ in range(55): self.meeting(hours=-3)
        future = self.meeting()
        response = self.client.get('/api/upcoming/?section=active').json()
        self.assertEqual([m['id'] for m in response['meetings']], [future.id])
        self.assertEqual(response['count'], 1)
        self.assertEqual(self.client.get('/api/upcoming/?section=completed').json()['count'], 55)

    def test_snooze_is_active_after_event_and_latest_alarm_wins(self):
        m = self.meeting(hours=-3, snoozed_at=self.now)
        self.assertEqual(self.client.get('/api/upcoming/?section=active').json()['meetings'][0]['alarm_status'], 'snoozed')
        Alarm.objects.create(meeting=m, remind_at=self.now, triggered=True, acknowledged_at=self.now)
        self.assertEqual(self.client.get('/api/upcoming/?section=active').json()['count'], 0)
        item = self.client.get('/api/upcoming/?section=completed').json()['meetings'][0]
        self.assertEqual(item['alarm_status'], 'dismissed')

    @patch('dashboard.views._get_whatsapp_live_status', return_value={})
    def test_dashboard_uses_snooze_state_and_omits_completed(self, _mock):
        self.meeting(hours=-4)
        m = self.meeting(hours=-2, snoozed_at=self.now)
        self.meeting(hours=0)
        response = self.client.get('/api/dashboard/stats/')
        self.assertEqual(response.status_code, 200)
        timeline = response.json()['today_timeline']
        self.assertEqual(timeline[0]['id'], m.id)
        self.assertEqual(timeline[0]['countdown_badge'], 'Snoozed')

    def test_section_cursor_and_owner_isolation(self):
        first = self.meeting(hours=1)
        second = self.meeting(hours=2)
        other = User.objects.create_user('other-schedule')
        Meeting.objects.create(user=other, title='Private', status='confirmed', starts_at=self.now)
        response = self.client.get('/api/upcoming/', {'section': 'active', 'after_start': first.starts_at.isoformat(), 'after_id': first.id}).json()
        self.assertEqual([m['id'] for m in response['meetings']], [second.id])

    def test_completed_pages_run_newest_first(self):
        older = self.meeting(hours=-5)
        newer = self.meeting(hours=-3)
        first = self.client.get('/api/upcoming/?section=completed').json()['meetings']
        self.assertEqual([m['id'] for m in first], [newer.id, older.id])
        rest = self.client.get('/api/upcoming/', {'section': 'completed', 'after_start': newer.starts_at.isoformat(), 'after_id': newer.id}).json()['meetings']
        self.assertEqual([m['id'] for m in rest], [older.id])
