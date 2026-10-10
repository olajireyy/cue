import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from dashboard.models import Alarm, Meeting, MeetingNotification, Message, NativePushDevice, PushSubscription
from dashboard.native_push import dispatch_meeting_native_pushes
from dashboard.push_notifications import dispatch_meeting_pushes
from dashboard.discovery_notifications import content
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

    def test_review_notice_shows_sender_context_missing_detail_and_excerpt(self):
        message = Message.objects.create(
            user=self.user, source='WhatsApp @ Project Team', sender='Ada',
            body='Let us discuss the project report on Thursday in the main hall.',
            received_at=timezone.now(),
            review_details={
                'reason': 'This may be about a discussion on Thursday.',
                'blocker': 'Cue found the date, but the message gives no time of day.',
            },
        )
        update = MeetingNotification.objects.create(message=message, kind='needs_review')
        title, body, url = content(update)
        self.assertEqual(title, 'Review · Ada in Project Team')
        self.assertIn('This may be about a discussion on Thursday.', body)
        self.assertIn('Time needed.', body)
        self.assertIn('Let us discuss the project report', body)
        self.assertLessEqual(len(body), 280)
        self.assertEqual(url, f'/inbox?tab=review&message={message.pk}')

        from dashboard.push_notifications import _meeting_payload
        browser = json.loads(_meeting_payload(update))
        self.assertEqual((browser['title'], browser['body']), (title, body))
        from dashboard.native_push import send_native_meeting_push
        device = NativePushDevice.objects.create(user=self.user, platform='android', token='review-device')
        with patch('dashboard.native_push._firebase_app'), patch('firebase_admin.messaging.send') as send:
            self.assertTrue(send_native_meeting_push(device, update))
            android = send.call_args.args[0].data
        self.assertEqual((android['title'], android['body']), (title, body))
        self.client.force_login(self.user)
        desktop = self.client.get('/api/native/alarm-state/').json()['notification_previews'][0]
        self.assertEqual((desktop['title'], desktop['body']), (title, body))

    def test_review_notice_handles_missing_date_and_older_explanation(self):
        message = Message.objects.create(user=self.user, source='email', sender='Bola',
                                         body='Design review at 3pm', received_at=timezone.now(),
                                         review_details={'reason': 'This may be about a design review at 3 PM.',
                                                         'blocker': 'Cue found the time, but the message gives no date.'})
        update = MeetingNotification.objects.create(message=message, kind='needs_review')
        self.assertIn('Date needed.', content(update)[1])
        message.review_details = {}
        message.save(update_fields=['review_details'])
        update = MeetingNotification.objects.get(pk=update.pk)
        title, body, _ = content(update)
        self.assertEqual(title, 'Review · Bola')
        self.assertIn('Design review at 3pm', body)
        self.assertIn('Check the details.', body)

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

    def test_confirm_alarm_and_detected_notifications_include_message_excerpt(self):
        message = Message.objects.create(
            user=self.user, source='WhatsApp @ Project Team', sender='Ada',
            body='Let us discuss the quarterly roadmap tomorrow at 2pm in the conference room.',
            received_at=timezone.now(),
        )
        self.meeting.source_message = message
        self.meeting.save(update_fields=['source_message'])

        detected_update = MeetingNotification.objects.create(meeting=self.meeting, kind='detected')
        title_det, body_det, _ = content(detected_update)
        self.assertIn('Detected', title_det)
        self.assertIn('Approve to set an alarm.', body_det)
        self.assertIn('“Let us discuss the quarterly roadmap', body_det)

        self.meeting.status = 'confirmed'
        self.meeting.save(update_fields=['status'])
        detected_update.kind = 'alarm_set'
        detected_update.save(update_fields=['kind'])
        title_set, body_set, _ = content(detected_update)
        self.assertIn('Alarm set', title_set)
        self.assertIn('“Let us discuss the quarterly roadmap', body_set)

    def test_due_alarm_payload_and_native_state_include_message_excerpt(self):
        message = Message.objects.create(
            user=self.user, source='WhatsApp @ Project Team', sender='Ada',
            body='Sprint retrospective starts at 4pm in room B.', received_at=timezone.now(),
        )
        self.meeting.source_message = message
        self.meeting.status = 'confirmed'
        self.meeting.save(update_fields=['source_message', 'status'])
        alarm = Alarm.objects.create(meeting=self.meeting, remind_at=self.meeting.starts_at)

        from dashboard.push_notifications import _payload
        web_payload = json.loads(_payload(alarm))
        self.assertIn('“Sprint retrospective starts at 4pm', web_payload['body'])

        self.client.force_login(self.user)
        res = self.client.get('/api/native/alarm-state/').json()
        self.assertTrue(res['version'])
        alarm_row = res['alarms'][0]
        self.assertIn('“Sprint retrospective starts at 4pm', alarm_row['body'])

    def test_native_sync_check_detects_changes_and_returns_version(self):
        self.client.force_login(self.user)
        initial_res = self.client.get('/api/native/alarm-state/').json()
        version = initial_res['version']
        self.assertTrue(version)

        check_same = self.client.get(f'/api/native/sync-check/?v={version}').json()
        self.assertFalse(check_same['changed'])
        self.assertEqual(check_same['version'], version)

        check_diff = self.client.get('/api/native/sync-check/?v=outdated123').json()
        self.assertTrue(check_diff['changed'])
        self.assertEqual(check_diff['version'], version)

        # Triggering a change (e.g. creating a notification) causes sync-check to report changed
        MeetingNotification.objects.create(meeting=self.meeting, kind='detected')
        check_after = self.client.get(f'/api/native/sync-check/?v={version}').json()
        self.assertTrue(check_after['changed'])
        self.assertNotEqual(check_after['version'], version)
