import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from dashboard.models import Meeting, MeetingNotification, NativePushDevice, PushSubscription
from dashboard.native_push import dispatch_meeting_native_pushes
from dashboard.push_notifications import dispatch_meeting_pushes
from dashboard.services import local_now


class MeetingNotificationDeliveryTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('notify-user', password='secret')
        self.meeting = Meeting.objects.create(
            user=self.user,
            title='Product review',
            starts_at=(local_now() + timedelta(hours=3)).isoformat(),
            source='email',
            status='pending',
        )

    def test_detected_meeting_push_includes_approval_action_data(self):
        update = MeetingNotification.objects.create(meeting=self.meeting, kind='detected')
        PushSubscription.objects.create(
            user=self.user, endpoint='https://push.example/device', p256dh='key', auth='auth'
        )
        payloads = []

        def accept(_subscription, payload):
            payloads.append(json.loads(payload))
            return True

        with patch('dashboard.push_notifications.send_push', side_effect=accept):
            self.assertEqual(dispatch_meeting_pushes(), 1)

        update.refresh_from_db()
        self.assertIsNotNone(update.web_sent_at)
        self.assertEqual(payloads[0]['notification_type'], 'detected')
        self.assertEqual(payloads[0]['meeting_id'], self.meeting.pk)
        self.assertIn('/inbox?meeting=', payloads[0]['url'])

    def test_auto_alarm_update_is_delivered_to_native_device(self):
        self.meeting.status = 'confirmed'
        self.meeting.save(update_fields=['status'])
        update = MeetingNotification.objects.create(meeting=self.meeting, kind='alarm_set')
        NativePushDevice.objects.create(user=self.user, platform='android', token='device-token')

        with patch('dashboard.native_push.send_native_meeting_push', return_value=True) as sender:
            self.assertEqual(dispatch_meeting_native_pushes(), 1)

        update.refresh_from_db()
        self.assertIsNotNone(update.native_sent_at)
        sender.assert_called_once()
