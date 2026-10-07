import base64,io,wave
from datetime import timedelta
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from dashboard.models import CustomSound,UserPreference,Meeting,Alarm
from dashboard.alarm_options import effective_options

def clip(seconds=2):
    out=io.BytesIO()
    with wave.open(out,'wb') as wav:
        wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(16000);wav.writeframes(b'\0\0'*(16000*seconds))
    return out.getvalue()

class SoundPreferenceTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user('sounds');self.client.force_login(self.user)
    def upload(self):
        return self.client.post('/api/sounds/',{'name':'My chime','audio':base64.b64encode(clip()).decode()},content_type='application/json')
    def test_upload_roundtrip_clipping_and_ownership(self):
        response=self.upload();self.assertEqual(response.status_code,201)
        key=response.json()['id'];audio=self.client.get(f'/api/sounds/audio/{key}/1/')
        self.assertEqual(audio.status_code,200)
        with wave.open(io.BytesIO(audio.content)) as wav:self.assertEqual(wav.getnframes(),16000)
        other=User.objects.create_user('other');self.client.force_login(other)
        self.assertEqual(self.client.get(f'/api/sounds/audio/{key}/1/').status_code,404)
        self.assertEqual(self.client.post('/api/rules/',{'alarm_sound':key},content_type='application/json').status_code,400)
    def test_preferences_inherit_and_event_overrides_are_retained(self):
        key=self.upload().json()['id']
        response=self.client.post('/api/rules/',{'alarm_sound':key,'notification_duration_seconds':0,'alarm_duration_seconds':15,'missed_alarm_retries':0,'vibration_enabled':False,'reminder_minutes_before':0},content_type='application/json')
        self.assertEqual(response.status_code,200,response.content)
        pref=UserPreference.objects.get(user=self.user);self.assertEqual(pref.reminder_minutes_before,0)
        meeting=Meeting.objects.create(user=self.user,title='Event',status='confirmed',starts_at=timezone.now()+timedelta(hours=1))
        self.assertEqual(effective_options(meeting)['notification_duration_seconds'],0)
        response=self.client.post(f'/api/meeting/edit/{meeting.pk}/',{'alarm_options':{'notification_duration_seconds':5}},content_type='application/json')
        self.assertEqual(response.status_code,200,response.content);meeting.refresh_from_db()
        self.assertEqual(effective_options(meeting)['notification_duration_seconds'],5)
        self.assertEqual(effective_options(meeting)['alarm_sound'],key)
        self.assertEqual(self.client.delete('/api/sounds/'+key[7:]+'/').status_code,409)
    def test_invalid_upload_and_quota(self):
        self.assertEqual(self.client.post('/api/sounds/',{'audio':'not audio'},content_type='application/json').status_code,400)
        for _ in range(5):self.assertEqual(self.upload().status_code,201)
        self.assertEqual(self.upload().status_code,400)
    def test_notification_silence_and_vibration_in_web_payload(self):
        import json
        from dashboard.push_notifications import _payload
        UserPreference.objects.create(user=self.user,delivery_options={'notification_duration_seconds':0,'vibration_enabled':False})
        meeting=Meeting.objects.create(user=self.user,title='Event',status='confirmed',starts_at=timezone.now()+timedelta(hours=1))
        alarm=Alarm.objects.create(meeting=meeting,kind='reminder',remind_at=timezone.now())
        payload=json.loads(_payload(alarm));self.assertTrue(payload['silent']);self.assertFalse(payload['vibration_enabled'])
    def test_invalid_lengths_do_not_write_preferences(self):
        for field,value in [('notification_duration_seconds',11),('alarm_duration_seconds',0),('missed_alarm_retries',3)]:
            self.assertEqual(self.client.post('/api/rules/',{field:value},content_type='application/json').status_code,400)

    def test_advance_alert_is_limited_to_thirty_minutes(self):
        self.assertEqual(self.client.post('/api/rules/',{'reminder_minutes_before':31},content_type='application/json').status_code,400)
        self.assertEqual(self.client.post('/api/rules/',{'reminder_minutes_before':30},content_type='application/json').status_code,200)
        meeting=Meeting.objects.create(user=self.user,title='Event',status='confirmed',starts_at=timezone.now()+timedelta(hours=2))
        self.assertEqual(self.client.post(f'/api/meeting/edit/{meeting.pk}/',{'reminder_minutes':31},content_type='application/json').status_code,400)
        self.assertEqual(self.client.post(f'/api/meeting/edit/{meeting.pk}/',{'reminder_minutes':30},content_type='application/json').status_code,200)

    def test_default_advance_change_preserves_override_and_cancelled_alarms(self):
        from dashboard.services import schedule_reminder
        starts=timezone.now()+timedelta(hours=2)
        shared=Meeting.objects.create(user=self.user,title='Shared',status='confirmed',starts_at=starts)
        override=Meeting.objects.create(user=self.user,title='Override',status='confirmed',starts_at=starts,reminder_lead_minutes=10)
        cancelled=Meeting.objects.create(user=self.user,title='Cancelled',status='confirmed',starts_at=starts)
        for event in (shared,override,cancelled):schedule_reminder(event,15)
        cancelled.alarms.update(triggered=True,acknowledged_at=timezone.now())
        self.assertEqual(self.client.post('/api/rules/',{'reminder_minutes_before':0},content_type='application/json').status_code,200)
        self.assertFalse(shared.alarms.filter(kind='heads_up',triggered=False).exists())
        self.assertTrue(override.alarms.filter(kind='heads_up',triggered=False).exists())
        self.assertFalse(cancelled.alarms.filter(triggered=False).exists())
