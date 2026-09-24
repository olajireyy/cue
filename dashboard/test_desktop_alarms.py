from datetime import datetime, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from dashboard.desktop_alarms import dispatch_due_desktop_alarms
from dashboard.models import Alarm, Meeting


class DesktopAlarmDispatchTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('desktop-owner', password='password')
        meeting = Meeting.objects.create(
            user=self.user, title='Team review', source='direct', status='confirmed',
            starts_at=(datetime.now() + timedelta(minutes=30)).isoformat(),
        )
        self.alarm = Alarm.objects.create(
            meeting=meeting, remind_at=(datetime.now() - timedelta(seconds=5)).isoformat(),
        )

    @patch('dashboard.desktop_alarms.subprocess.Popen')
    @patch('dashboard.desktop_alarms.platform.system', return_value='Windows')
    def test_due_alarm_opens_one_window(self, _platform, launch):
        self.assertEqual(dispatch_due_desktop_alarms(), 1)
        self.assertEqual(dispatch_due_desktop_alarms(), 0)
        launch.assert_called_once()
        self.alarm.refresh_from_db()
        self.assertIsNotNone(self.alarm.desktop_alerted_at)

    @patch('dashboard.desktop_alarms.subprocess.Popen', side_effect=OSError('failed'))
    @patch('dashboard.desktop_alarms.platform.system', return_value='Windows')
    def test_launch_failure_can_retry(self, _platform, _launch):
        self.assertEqual(dispatch_due_desktop_alarms(), 0)
        self.alarm.refresh_from_db()
        self.assertIsNone(self.alarm.desktop_alerted_at)

    @patch('dashboard.desktop_alarms.subprocess.Popen')
    @patch('dashboard.desktop_alarms.platform.system', return_value='Linux')
    def test_server_does_not_open_desktop_window(self, _platform, launch):
        self.assertEqual(dispatch_due_desktop_alarms(), 0)
        launch.assert_not_called()
