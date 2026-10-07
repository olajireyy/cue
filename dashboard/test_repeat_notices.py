from datetime import timedelta
from unittest.mock import patch
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from dashboard.models import Meeting, MeetingNotification, UserPreference, NativePushDevice, Message, _to_naive_dt
from dashboard.discovery_notifications import repeat_interval, prepare_repeats
from dashboard.native_push import dispatch_meeting_native_pushes

class RepeatNoticeTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user('repeat-notices')
        self.pref=UserPreference.objects.create(user=self.user)
        self.now=timezone.now()
        self.meeting=Meeting.objects.create(user=self.user,title='Review',status='pending',starts_at=self.now+timedelta(hours=3))
        self.update=MeetingNotification.objects.create(meeting=self.meeting,kind='detected',native_sent_at=self.now,repeat_started_at=self.now)
    def test_default_and_auto_bands(self):
        self.assertEqual(self.pref.notice_repeat,'auto')
        for hours,minutes in [(240,10080),(120,1440),(36,720),(12,360),(3,60),(.5,30)]:
            self.meeting.starts_at=self.now+timedelta(hours=hours)
            self.assertEqual(repeat_interval(self.update,'auto',_to_naive_dt(self.now)),timedelta(minutes=minutes))
    def test_new_round_is_once_and_resets_delivery_receipts(self):
        self.update.native_delivered=[10];self.update.save()
        prepare_repeats(_to_naive_dt(self.now+timedelta(minutes=59)))
        self.update.refresh_from_db();self.assertEqual(self.update.repeat_sequence,0)
        prepare_repeats(_to_naive_dt(self.now+timedelta(hours=1)))
        prepare_repeats(_to_naive_dt(self.now+timedelta(hours=1)))
        self.update.refresh_from_db();self.assertEqual(self.update.repeat_sequence,1)
        self.assertEqual(self.update.native_delivered,[]);self.assertIsNone(self.update.native_sent_at)
    def test_off_handled_and_started_never_repeat(self):
        for status in ('confirmed','dismissed'):
            self.meeting.status=status;self.meeting.save();prepare_repeats(_to_naive_dt(self.now+timedelta(hours=1)))
            self.update.refresh_from_db();self.assertEqual(self.update.repeat_sequence,0)
        self.meeting.status='pending';self.meeting.save();self.pref.notice_repeat='off';self.pref.save()
        prepare_repeats(_to_naive_dt(self.now+timedelta(hours=1)))
        self.update.refresh_from_db();self.assertEqual(self.update.repeat_sequence,0)
        self.assertIsNone(repeat_interval(self.update,'auto',_to_naive_dt(self.meeting.starts_at)))
    def test_unknown_time_uses_daily_and_dismiss_stops_it(self):
        msg=Message.objects.create(user=self.user,source='email',body='Meeting later',received_at=self.now)
        update=MeetingNotification.objects.create(message=msg,kind='needs_review')
        self.assertEqual(repeat_interval(update,'auto',_to_naive_dt(self.now)),timedelta(days=1))
        msg.review_dismissed_at=self.now;msg.save()
        self.assertIsNone(repeat_interval(update,'auto',_to_naive_dt(self.now)))
    def test_native_repeat_delivers_once_per_round(self):
        device=NativePushDevice.objects.create(user=self.user,platform='android',token='test-repeat')
        self.update.native_delivered=[device.pk];self.update.save()
        with patch('dashboard.native_push.send_native_meeting_push',return_value=True) as send:
            dispatch_meeting_native_pushes(_to_naive_dt(self.now+timedelta(hours=1)))
            dispatch_meeting_native_pushes(_to_naive_dt(self.now+timedelta(hours=1,minutes=1)))
            self.assertEqual(send.call_count,1)
    def test_fixed_setting_validation_and_save(self):
        self.client.force_login(self.user)
        response=self.client.post('/api/rules/',{'notice_repeat':'6h'},content_type='application/json')
        self.assertEqual(response.status_code,200)
        self.pref.refresh_from_db();self.assertEqual(self.pref.notice_repeat,'6h')
        self.assertEqual(self.client.post('/api/rules/',{'notice_repeat':'bad'},content_type='application/json').status_code,400)

    def test_browser_retry_does_not_repeat_successful_recipient(self):
        from dashboard.models import PushSubscription
        from dashboard.push_notifications import dispatch_meeting_pushes
        good=PushSubscription.objects.create(user=self.user,endpoint='https://example.test/good',p256dh='key',auth='auth')
        bad=PushSubscription.objects.create(user=self.user,endpoint='https://example.test/bad',p256dh='key',auth='auth')
        with patch('dashboard.push_notifications.send_push',side_effect=lambda sub,payload: sub.pk==good.pk) as send:
            dispatch_meeting_pushes(_to_naive_dt(self.now))
            dispatch_meeting_pushes(_to_naive_dt(self.now+timedelta(minutes=1)))
            self.assertEqual([call.args[0].pk for call in send.call_args_list].count(good.pk),1)
            self.assertEqual([call.args[0].pk for call in send.call_args_list].count(bad.pk),2)
    def test_alarm_set_never_repeats_and_fixed_intervals_are_exact(self):
        for choice,minutes in [('30m',30),('1h',60),('6h',360),('12h',720),('1d',1440),('7d',10080)]:
            self.assertEqual(repeat_interval(self.update,choice,_to_naive_dt(self.now)),timedelta(minutes=minutes))
        self.update.kind='alarm_set';self.meeting.status='confirmed'
        self.assertIsNone(repeat_interval(self.update,'auto',_to_naive_dt(self.now)))
