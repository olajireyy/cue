import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from dashboard.models import Alarm, Meeting, MeetingNotification, Message, NativePushDevice, PushSubscription
from dashboard.native_push import dispatch_meeting_native_pushes
from dashboard.push_notifications import dispatch_meeting_pushes
from dashboard.services import IngestionResult, local_now
from dashboard.whatsapp_socket_api import _queue_new_notices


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
        Alarm.objects.create(meeting=self.meeting, remind_at=self.meeting.starts_at)
        update = MeetingNotification.objects.create(meeting=self.meeting, kind='alarm_set')
        NativePushDevice.objects.create(user=self.user, platform='android', token='device-token')

        with patch('dashboard.native_push.send_native_meeting_push', return_value=True) as sender:
            self.assertEqual(dispatch_meeting_native_pushes(), 1)

        update.refresh_from_db()
        self.assertIsNotNone(update.native_sent_at)
        sender.assert_called_once()

    def test_targeted_whatsapp_delivery_leaves_other_notices_for_cron(self):
        first = MeetingNotification.objects.create(meeting=self.meeting, kind='detected')
        second_meeting = Meeting.objects.create(
            user=self.user, title='Another review',
            starts_at=(local_now() + timedelta(hours=4)).isoformat(),
            source='whatsapp', status='pending',
        )
        second = MeetingNotification.objects.create(meeting=second_meeting, kind='detected')
        PushSubscription.objects.create(user=self.user, endpoint='https://push.example/device', p256dh='key', auth='auth')
        NativePushDevice.objects.create(user=self.user, platform='android', token='device-token')

        with patch('dashboard.push_notifications.send_push', return_value=True) as web, \
             patch('dashboard.native_push.send_native_meeting_push', return_value=True) as native:
            self.assertEqual(dispatch_meeting_pushes(notification_ids=[first.pk]), 1)
            self.assertEqual(dispatch_meeting_native_pushes(notification_ids=[first.pk]), 1)
            web.assert_called_once()
            native.assert_called_once()

        first.refresh_from_db()
        second.refresh_from_db()
        self.assertIsNotNone(first.web_sent_at)
        self.assertIsNotNone(first.native_sent_at)
        self.assertIsNone(second.web_sent_at)
        self.assertIsNone(second.native_sent_at)

    def test_whatsapp_ingestion_starts_immediate_delivery_after_commit(self):
        message = Message.objects.create(user=self.user, source='whatsapp', body='Meeting tomorrow at 3', received_at=timezone.now())
        notice = MeetingNotification.objects.create(message=message, kind='needs_review')
        with patch('dashboard.whatsapp_socket_api.threading.Thread') as worker:
            with self.captureOnCommitCallbacks(execute=True):
                _queue_new_notices(IngestionResult(message, []))
            worker.return_value.start.assert_called_once()
            self.assertEqual(worker.call_args.kwargs['args'], ([notice.pk],))
