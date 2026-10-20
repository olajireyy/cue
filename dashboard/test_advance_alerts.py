from datetime import timedelta
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone
from dashboard.models import Alarm, Meeting, EmailAccount, Message, GoogleLinkAttempt
from dashboard.services import schedule_reminder
from dashboard.alarm_options import event_countdown

class AdvanceAlertTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user('advance')
        self.client.force_login(self.user)
        self.now=timezone.now().replace(microsecond=0)
        self.meeting=Meeting.objects.create(user=self.user,title='Event',status='confirmed',starts_at=self.now+timedelta(hours=2))
        schedule_reminder(self.meeting,15,now=self.now)
    def test_timing_and_acknowledgement_are_separate(self):
        advance=self.meeting.alarms.get(kind='heads_up')
        main=self.meeting.alarms.get(kind='alarm')
        self.assertEqual(main.remind_at,self.meeting.starts_at)
        self.assertEqual(advance.remind_at,main.remind_at-timedelta(minutes=15))
        self.assertEqual(self.client.post(f'/api/alarms/dismiss/{advance.pk}/').status_code,200)
        main.refresh_from_db(); self.assertFalse(main.triggered)
        self.assertEqual(self.client.post(f'/api/alarms/snooze/{advance.pk}/',{'minutes':1},content_type='application/json').status_code,400)
    def test_cancel_from_delivered_reminder_cancels_all_alerts_and_preserves_event(self):
        reminder=self.meeting.alarms.filter(kind='reminder').first()
        reminder.triggered=True;reminder.acknowledged_at=self.now;reminder.save()
        response=self.client.post(f'/api/alarms/cancel-event/{reminder.pk}/')
        self.assertEqual(response.status_code,200)
        self.assertFalse(self.meeting.alarms.filter(triggered=False).exists())
        self.meeting.refresh_from_db();self.assertEqual(self.meeting.status,'confirmed')
    def test_automatic_alarm_notice_can_cancel_alarm(self):
        from dashboard.models import MeetingNotification
        from dashboard.discovery_notifications import actionable
        from dashboard.services import local_now
        update=MeetingNotification.objects.create(meeting=self.meeting,kind='alarm_set')
        response=self.client.post('/api/native/discovery-action/',{'notification_id':update.pk,'action':'dismiss'},content_type='application/json')
        self.assertEqual(response.status_code,200)
        self.assertFalse(self.meeting.alarms.filter(triggered=False).exists())
        self.assertFalse(actionable(update,local_now()))
    def test_cancel_is_owner_scoped(self):
        other=User.objects.create_user('other')
        self.client.force_login(other)
        self.assertEqual(self.client.post(f'/api/alarms/cancel-event/{self.meeting.alarms.first().pk}/').status_code,404)
        self.assertTrue(self.meeting.alarms.filter(triggered=False).exists())
    def test_native_cancel_replays_after_reminder_acknowledgement(self):
        reminder=self.meeting.alarms.filter(kind='reminder').first()
        reminder.triggered=True;reminder.save()
        at=int(reminder.remind_at.timestamp()*1000)
        payload={'alarm_id':reminder.pk,'expected_at':at,'target_at':at,'action':'cancel_alarm'}
        for _ in range(2):
            self.assertTrue(self.client.post('/api/native/alarm-action/',payload,content_type='application/json').json()['applied'])
        self.assertFalse(self.meeting.alarms.filter(triggered=False).exists())
    def test_heads_up_cannot_auto_snooze(self):
        alarm=self.meeting.alarms.get(kind='heads_up');at=int(alarm.remind_at.timestamp()*1000)
        self.assertFalse(self.client.post('/api/native/alarm-action/',{'alarm_id':alarm.pk,'expected_at':at,'target_at':at+60000,'action':'auto_snooze'},content_type='application/json').json()['applied'])
    def test_zero_lead_has_only_one_actual_alarm(self):
        schedule_reminder(self.meeting,0,replace=True,now=self.now)
        self.assertEqual(self.meeting.alarms.filter(kind='alarm').count(),1)
        self.assertFalse(self.meeting.alarms.filter(kind='heads_up').exists())
    def test_countdown_units(self):
        for minutes,text in [(1,'1 minute'),(15,'15 minutes'),(60,'1 hour'),(180,'3 hours'),(1440,'1 day'),(2880,'2 days')]:
            self.assertEqual(event_countdown(self.now+timedelta(minutes=minutes),self.now),'Event in '+text)
    def test_migration_preserves_dismissed_and_snoozed_rows(self):
        from django.apps import apps
        from importlib import import_module
        self.meeting.alarms.all().delete()
        row=Alarm.objects.create(meeting=self.meeting,remind_at=self.meeting.starts_at-timedelta(minutes=15))
        migrate=import_module('dashboard.migrations.0030_message_provider_id_alter_alarm_kind_and_more').split_advance_alerts
        migrate(apps,None);row.refresh_from_db()
        self.assertEqual(row.kind,'heads_up');self.assertTrue(self.meeting.alarms.filter(kind='alarm',remind_at=self.meeting.starts_at).exists())
        self.meeting.alarms.all().delete()
        row=Alarm.objects.create(meeting=self.meeting,remind_at=self.meeting.starts_at-timedelta(minutes=15),triggered=True,acknowledged_at=self.now)
        migrate(apps,None);self.assertEqual(self.meeting.alarms.count(),1)

@override_settings(GOOGLE_OAUTH_CLIENT_ID='test-client',GOOGLE_OAUTH_CLIENT_SECRET='test-secret')
class NativeGoogleLinkTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user('google-native');self.client.force_login(self.user)
    def start(self):
        response=self.client.get('/api/email/google/connect/?native=1')
        self.assertEqual(response.status_code,200)
        return parse_qs(urlparse(response.json()['authorization_url']).query)['state'][0]
    @patch('dashboard.gmail_oauth.gmail_profile',return_value={'emailAddress':'native@example.com'})
    @patch('dashboard.gmail_oauth.exchange_code',return_value={'access_token':'access','refresh_token':'refresh','expires_in':3600,'scope':'https://www.googleapis.com/auth/gmail.readonly'})
    def test_system_browser_callback_works_without_session_and_is_single_use(self,exchange,profile):
        state=self.start();self.client.logout()
        response=self.client.get('/api/email/google/callback/',{'state':state,'code':'code'})
        self.assertContains(response,'cue://open/integrations?gmail=connected')
        self.assertEqual(EmailAccount.objects.get().user_id,self.user.pk)
        self.assertEqual(GoogleLinkAttempt.objects.count(),0)
        self.client.get('/api/email/google/callback/',{'state':state,'code':'code'})
        self.assertEqual(exchange.call_count,1)
    @patch('dashboard.gmail_oauth.exchange_code')
    def test_expired_attempt_and_signed_state_without_session_cannot_link(self,exchange):
        state=self.start();GoogleLinkAttempt.objects.update(created_at=timezone.now()-timedelta(minutes=11));self.client.logout()
        self.client.get('/api/email/google/callback/',{'state':state,'code':'code'})
        exchange.assert_not_called()
    def test_cancel_consumes_attempt(self):
        state=self.start();self.client.logout()
        self.assertContains(self.client.get('/api/email/google/callback/',{'state':state,'error':'access_denied'}),'gmail=cancelled')
        self.assertFalse(GoogleLinkAttempt.objects.exists());self.assertFalse(EmailAccount.objects.exists())

class GmailScanEfficiencyTests(TestCase):
    @patch('dashboard.gmail_oauth.access_token',return_value='token')
    @patch('dashboard.gmail_oauth.httpx.get')
    def test_known_provider_ids_skip_body_downloads(self,get,token):
        from dashboard.gmail_oauth import fetch_gmail_messages
        user=User.objects.create_user('scan');account=EmailAccount.objects.create(user=user,name='Gmail',email='test@example.com',host='gmail.googleapis.com')
        Message.objects.create(user=user,source=f'email:{account.pk}',provider_id='known',body='already scanned',received_at=timezone.now())
        get.return_value=Mock(json=lambda:{'messages':[{'id':'known'}]})
        self.assertEqual(fetch_gmail_messages(account),[]);self.assertEqual(get.call_count,1)
