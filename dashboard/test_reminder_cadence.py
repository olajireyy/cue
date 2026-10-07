from datetime import timedelta
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from dashboard.models import Meeting, Alarm, compute_reminder_schedule, _to_aware_dt
from dashboard.services import schedule_reminder
from dashboard.views import _display_alarm, _schedule_state

class ReminderCadenceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('cadence')
        self.client.force_login(self.user)
        self.now = timezone.now().replace(microsecond=0)
        self.meeting = Meeting.objects.create(user=self.user, title='Future event', status='confirmed', starts_at=self.now+timedelta(days=40), reminder_tier='gentle')
    def test_levels_generate_real_distinct_times(self):
        for tier, expected in [('gentle',3), ('standard',6), ('intensive',10)]:
            self.meeting.reminder_tier=tier;self.meeting.save()
            schedule_reminder(self.meeting,15,replace=True,now=self.now)
            self.assertEqual(self.meeting.alarms.count(),expected)
        ids=list(self.meeting.alarms.values_list('id',flat=True))
        schedule_reminder(self.meeting,15,now=self.now)
        self.assertEqual(list(self.meeting.alarms.values_list('id',flat=True)),ids)
    def test_custom_repeats_and_none(self):
        start=self.now+timedelta(hours=12)
        times=compute_reminder_schedule(start,'custom','weekly','2_hours',now=self.now)
        self.assertEqual(len(times),6)
        self.assertEqual(len(compute_reminder_schedule(start,'custom','weekly','none',now=self.now)),1)
    def test_edit_rebuilds_future_only_and_keeps_lead_override(self):
        schedule_reminder(self.meeting,15,now=self.now)
        dismissed=Alarm.objects.create(meeting=self.meeting,remind_at=self.now-timedelta(hours=1),triggered=True,acknowledged_at=self.now)
        snoozed=Alarm.objects.create(meeting=self.meeting,remind_at=self.now+timedelta(minutes=4),snoozed_at=self.now)
        url=f'/api/meeting/edit/{self.meeting.id}/'
        response=self.client.post(url,{'reminder_tier':'intensive','reminder_minutes':7},content_type='application/json')
        self.assertEqual(response.status_code,200)
        self.assertTrue(Alarm.objects.filter(pk=dismissed.pk).exists())
        self.assertTrue(Alarm.objects.filter(pk=snoozed.pk).exists())
        self.assertEqual(_display_alarm(self.meeting).pk,snoozed.pk)
        self.meeting.refresh_from_db();self.assertEqual(self.meeting.reminder_lead_minutes,7)
        self.client.post(url,{'reminder_tier':'gentle'},content_type='application/json')
        self.assertTrue(self.meeting.alarms.filter(remind_at=self.meeting.starts_at-timedelta(minutes=7)).exists())
        self.assertFalse(self.meeting.alarms.filter(remind_at=self.meeting.starts_at-timedelta(days=30)).exists())
    def test_dismissed_occurrence_does_not_hide_future_reminders(self):
        schedule_reminder(self.meeting,15,now=self.now)
        first=self.meeting.alarms.first();first.triggered=True;first.acknowledged_at=self.now;first.save()
        self.assertNotEqual(_display_alarm(self.meeting).pk,first.pk)
        self.assertEqual(_schedule_state(Meeting.objects.filter(pk=self.meeting.pk)).get().schedule_completed,0)
    def test_past_points_skipped_and_lead_deduplicated(self):
        self.meeting.starts_at=self.now+timedelta(minutes=45);self.meeting.save()
        schedule_reminder(self.meeting,30,now=self.now)
        self.assertEqual(self.meeting.alarms.count(),1)
    def test_invalid_level_rejected_without_changes(self):
        response=self.client.post(f'/api/meeting/edit/{self.meeting.pk}/',{'reminder_tier':'bad'},content_type='application/json')
        self.assertEqual(response.status_code,400)
        self.meeting.refresh_from_db();self.assertEqual(self.meeting.reminder_tier,'gentle')

    def test_dismissing_reminder_keeps_main_alarm_active(self):
        schedule_reminder(self.meeting,15,now=self.now)
        reminder=self.meeting.alarms.filter(kind='reminder').first()
        main=self.meeting.alarms.get(kind='alarm')
        response=self.client.post(f'/api/alarms/dismiss/{reminder.pk}/')
        self.assertEqual(response.status_code,200)
        main.refresh_from_db();self.meeting.refresh_from_db();reminder.refresh_from_db()
        self.assertFalse(main.triggered)
        self.assertEqual(self.meeting.status,'confirmed')
        self.assertEqual(reminder.status_label,'delivered')
        self.assertTrue(self.meeting.alarms.filter(pk=main.pk, triggered=False).exists())

    def test_reminder_push_uses_notification_type_and_sound(self):
        import json
        from dashboard.push_notifications import _payload
        from dashboard.models import UserPreference
        UserPreference.objects.create(user=self.user,notification_sound='soft',alarm_sound='siren')
        schedule_reminder(self.meeting,15,now=self.now)
        reminder=self.meeting.alarms.filter(kind='reminder').first()
        payload=json.loads(_payload(reminder))
        self.assertEqual(payload['notification_type'],'reminder')
        self.assertNotIn('snooze',payload['body'])
        rows=self.client.get('/api/native/alarm-state/').json()['alarms']
        self.assertEqual(next(row for row in rows if row['id']==reminder.pk)['sound'],'soft')
        self.assertEqual(next(row for row in rows if row['kind']=='alarm')['sound'],'siren')

    def test_migration_keeps_main_alarm_and_legacy_single_alarm(self):
        import importlib
        from django.apps import apps
        migration=importlib.import_module('dashboard.migrations.0028_alarm_kind')
        early=Alarm.objects.create(meeting=self.meeting,remind_at=self.meeting.starts_at-timedelta(days=1))
        main=Alarm.objects.create(meeting=self.meeting,remind_at=self.meeting.starts_at-timedelta(minutes=15))
        legacy=Meeting.objects.create(user=self.user,title='Legacy',status='confirmed',starts_at=self.now+timedelta(hours=1))
        single=Alarm.objects.create(meeting=legacy,remind_at=self.now+timedelta(minutes=17))
        migration.classify_existing(apps,None)
        early.refresh_from_db();main.refresh_from_db();single.refresh_from_db()
        self.assertEqual((early.kind,main.kind,single.kind),('reminder','alarm','alarm'))
