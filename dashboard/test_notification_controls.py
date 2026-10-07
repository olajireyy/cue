import json
from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth.models import User
from django.test import TestCase, Client
from django.utils import timezone
from dashboard.models import Alarm, Meeting, Message, MeetingNotification, NativePushDevice, UserPreference
from dashboard.native_push import dispatch_meeting_native_pushes
from dashboard.services import ingest_message
from dashboard.alarm_options import effective_options

class NotificationControlTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user('actions')
        self.client.force_login(self.user)
        self.pref=UserPreference.objects.create(user=self.user, snooze_minutes=1, alarm_sound='siren', notification_sound='cue')
        self.meeting=Meeting.objects.create(user=self.user,title='Review',status='pending', starts_at=timezone.now()+timedelta(hours=2))
        self.update=MeetingNotification.objects.create(meeting=self.meeting,kind='detected')
    def post(self,url,data): return self.client.post(url,json.dumps(data),content_type='application/json')
    def action(self,action='approve'): return self.post('/api/native/discovery-action/',{'notification_id':self.update.id,'action':action})
    def test_approve_sets_alarm_idempotently_and_stops_detection_delivery(self):
        self.assertEqual(self.action().status_code,200)
        alarm=Alarm.objects.filter(meeting=self.meeting, kind="alarm").order_by("remind_at").first()
        ids = set(self.meeting.alarms.values_list("id", flat=True))
        self.action(); self.assertEqual(Alarm.objects.filter(meeting=self.meeting, kind="alarm").order_by("remind_at").first().id,alarm.id)
        self.assertEqual(set(self.meeting.alarms.values_list("id", flat=True)), ids)
        with patch('dashboard.native_push.send_native_meeting_push') as send:
            self.assertEqual(dispatch_meeting_native_pushes(),0); send.assert_not_called()
    def test_stale_approve_never_resurrects_dismissed_event(self):
        self.action('dismiss');self.action('approve');self.meeting.refresh_from_db()
        self.assertEqual(self.meeting.status,'dismissed');self.assertFalse(self.meeting.alarms.exists())
    def test_action_is_owner_scoped_and_csrf_protected(self):
        other=User.objects.create_user('other-actions');self.client.force_login(other)
        self.assertEqual(self.action().status_code,404)
        strict=Client(enforce_csrf_checks=True);strict.force_login(self.user)
        self.assertEqual(strict.post('/api/native/discovery-action/',json.dumps({'notification_id':self.update.id,'action':'approve'}),content_type='application/json').status_code,403)
    def test_failed_device_does_not_renotify_successful_phone(self):
        good=NativePushDevice.objects.create(user=self.user,platform='android',token='good')
        bad=NativePushDevice.objects.create(user=self.user,platform='android',token='bad')
        def delivery(device, update):
            if device.pk==bad.pk: raise RuntimeError('unavailable')
            return True
        with patch('dashboard.native_push.send_native_meeting_push',side_effect=delivery) as send:
            dispatch_meeting_native_pushes(); dispatch_meeting_native_pushes()
            self.assertEqual([c.args[0].pk for c in send.call_args_list].count(good.pk),1)
        self.meeting.status='confirmed';self.meeting.save()
        with patch('dashboard.native_push.send_native_meeting_push') as send:
            dispatch_meeting_native_pushes();send.assert_not_called()
    def test_incomplete_message_queues_review_and_dismiss_is_final(self):
        result=ingest_message(user=self.user,source='email',body='Meeting tomorrow, time to be confirmed',external_id='incomplete')
        self.assertFalse(result.meetings)
        update=MeetingNotification.objects.get(message=result.message)
        self.assertEqual(update.kind,'needs_review')
        NativePushDevice.objects.create(user=self.user,platform='android',token='review')
        with patch('dashboard.native_push.send_native_meeting_push',return_value=True):
            self.assertEqual(dispatch_meeting_native_pushes(),2)
        self.update=update;self.assertEqual(self.action('approve').status_code,400)
        self.assertEqual(self.action('dismiss').status_code,200)
        result.message.refresh_from_db();self.assertIsNotNone(result.message.review_dismissed_at)
    def test_overrides_survive_settings_change_and_reset_inherits(self):
        self.meeting.alarm_options={'snooze_minutes':3,'alarm_sound':'radar'};self.meeting.save()
        self.pref.snooze_minutes=7;self.pref.save()
        self.assertEqual(effective_options(self.meeting,self.pref)['snooze_minutes'],3)
        self.assertEqual(self.post(f'/api/meeting/edit/{self.meeting.id}/',{'alarm_options':{}}).status_code,200)
        self.meeting.refresh_from_db();self.assertEqual(effective_options(self.meeting,self.pref)['snooze_minutes'],7)
    def test_one_minute_default_applies_to_snooze_and_native_snapshot(self):
        self.action();alarm=Alarm.objects.filter(meeting=self.meeting, kind="alarm").order_by("remind_at").first()
        start=timezone.now();self.post(f'/api/alarms/snooze/{alarm.id}/',{})
        alarm.refresh_from_db();self.assertAlmostEqual((alarm.remind_at-start).total_seconds(),60,delta=3)
        row=self.client.get('/api/native/alarm-state/').json()['alarms'][0]
        self.assertEqual((row['snooze'],row['sound']),(1,'siren'))
    def test_override_edit_does_not_reset_snoozed_alarm(self):
        self.action();alarm=Alarm.objects.filter(meeting=self.meeting, kind="alarm").order_by("remind_at").first()
        alarm.snoozed_at=timezone.now();alarm.save()
        self.assertEqual(self.post(f'/api/meeting/edit/{self.meeting.id}/',{'alarm_options':{'snooze_minutes':2}}).status_code,200)
        alarm.refresh_from_db();self.assertIsNotNone(alarm.snoozed_at)
        row=self.client.get('/api/alarms/').json()['alarms'][0]
        self.assertEqual(row['alarm_options']['snooze_minutes'],2)
    def test_invalid_overrides_do_not_save(self):
        for value in (0,1441,True,1.5):
            self.assertEqual(self.post(f'/api/meeting/edit/{self.meeting.id}/',{'alarm_options':{'snooze_minutes':value}}).status_code,400)
    @patch('dashboard.views._get_whatsapp_live_status',return_value={})
    def test_due_alarm_leaves_next_up_until_snoozed(self,_):
        self.action();alarm=Alarm.objects.filter(meeting=self.meeting, kind="alarm").order_by("remind_at").first();alarm.remind_at=timezone.now();alarm.save()
        self.assertFalse(self.client.get('/api/dashboard/stats/').json()['today_timeline'])
        self.post(f'/api/alarms/snooze/{alarm.id}/',{})
        self.assertEqual(self.client.get('/api/dashboard/stats/').json()['today_timeline'][0]['countdown_badge'],'Snoozed')
