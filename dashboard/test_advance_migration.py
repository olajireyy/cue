from datetime import timedelta

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone


class AdvanceAlertMigrationTests(TransactionTestCase):
    def test_long_advance_becomes_reminder_and_thirty_minute_alert(self):
        previous = ('dashboard', '0032_remove_userpreference_pref_alarm_sound_valid_and_more')
        current = ('dashboard', '0033_cap_advance_alert_at_30_minutes')
        executor = MigrationExecutor(connection)
        executor.migrate([previous])
        try:
            old = executor.loader.project_state([previous]).apps
            User = old.get_model('auth', 'User')
            Preference = old.get_model('dashboard', 'UserPreference')
            Meeting = old.get_model('dashboard', 'Meeting')
            Alarm = old.get_model('dashboard', 'Alarm')
            user = User.objects.create(username='long-advance')
            Preference.objects.create(user=user, reminder_minutes_before=90)
            starts_at = timezone.now() + timedelta(hours=4)
            meeting = Meeting.objects.create(user=user, title='Test event', source='direct',
                                             status='confirmed', starts_at=starts_at)
            early = Alarm.objects.create(meeting=meeting, kind='heads_up',
                                         remind_at=starts_at - timedelta(minutes=90))
            cadence = Alarm.objects.create(meeting=meeting, kind='reminder',
                                           remind_at=starts_at - timedelta(minutes=30))

            executor = MigrationExecutor(connection)
            executor.migrate([current])
            from dashboard.models import Alarm as CurrentAlarm, UserPreference
            self.assertEqual(UserPreference.objects.get(user_id=user.pk).reminder_minutes_before, 30)
            self.assertEqual(CurrentAlarm.objects.get(pk=early.pk).kind, 'reminder')
            self.assertEqual(CurrentAlarm.objects.get(pk=cadence.pk).kind, 'heads_up')
        finally:
            MigrationExecutor(connection).migrate([current])
