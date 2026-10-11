from datetime import datetime, timedelta, timezone as dt_timezone
import json
from io import StringIO
from unittest.mock import patch
import uuid

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import call_command, CommandError
from django.test import SimpleTestCase, TestCase, override_settings

from cue.watchers.email_client import EmailBatch
from cue.watchers.email_watcher import RawEmail
from cue.extractor.models import Meeting as ExtractedMeeting
from dashboard.email_scanner import scan_account, scan_accounts
from dashboard.models import Alarm, EmailAccount, Meeting, Message, UserPreference
from dashboard.services import ingest_message, ingest_whatsapp_message, local_now, strip_whatsapp_trailing_author, sanitize_whatsapp_capture
from dashboard.worker_lock import worker_lock


class WorkerLockTests(SimpleTestCase):
    def test_second_worker_excluded_and_lock_released(self):
        # Inherit workspace ACLs; private Windows temp directories can exclude
        # sandboxed test processes before the lock code itself is exercised.
        path = settings.BASE_DIR / f'.worker-lock-test-{uuid.uuid4().hex}'
        self.addCleanup(path.unlink, missing_ok=True)
        with worker_lock(path) as first:
            self.assertTrue(first)
            with worker_lock(path) as second:
                self.assertFalse(second)
        with worker_lock(path) as restarted:
            self.assertTrue(restarted)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class ReviewDismissTests(TestCase):
    def test_dismiss_hides_review_without_deleting_scan_log(self):
        user = User.objects.create_user('review-owner', password='testing')
        message = Message.objects.create(user=user, source='Direct Ingest', sender='Contact',
                                         body='Possible meeting tomorrow', received_at=datetime.now().isoformat())
        url = f'/api/history/{message.pk}/dismiss-review/'
        self.client.force_login(user)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.get('/api/inbox/count/').json()['needs_review_count'], 1)
        self.assertEqual(self.client.post(url, HTTP_X_REQUESTED_WITH='XMLHttpRequest').status_code, 200)
        self.assertEqual(self.client.post(url, HTTP_X_REQUESTED_WITH='XMLHttpRequest').status_code, 200)
        self.assertEqual(self.client.get('/api/inbox/count/').json()['needs_review_count'], 0)
        self.assertEqual(self.client.get('/api/history/?filter=review').json()['count'], 0)
        self.assertEqual(self.client.get('/api/history/').json()['messages'][0]['id'], message.pk)
        message.refresh_from_db()
        self.assertIsNotNone(message.review_dismissed_at)

    def test_other_user_cannot_dismiss(self):
        owner = User.objects.create_user('review-owner', password='testing')
        other = User.objects.create_user('another-reviewer', password='testing')
        message = Message.objects.create(user=owner, source='Direct Ingest', sender='Contact',
                                         body='Possible meeting tomorrow', received_at=datetime.now().isoformat())
        self.client.force_login(other)
        response = self.client.post(f'/api/history/{message.pk}/dismiss-review/',
                                    HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 404)
        message.refresh_from_db()
        self.assertIsNone(message.review_dismissed_at)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class PipelineTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('pipeline', password='testing')
        self.pref = UserPreference.objects.create(user=self.user, trigger_keywords='meeting, defense',
                                                  auto_alarm=True, reminder_minutes_before=15)
        self.now = datetime(2026, 9, 12, 10)

    def ingest(self, **kwargs):
        values = dict(user=self.user, source='email:1', sender='Supervisor',
                      body='Defense tomorrow at 3pm', received_at=self.now,
                      now=self.now, external_id='uid-1')
        values.update(kwargs)
        return ingest_message(**values)

    def test_one_message_meeting_and_alarm_on_retry(self):
        first = self.ingest()
        second = self.ingest()
        self.assertTrue(second.duplicate)
        self.assertEqual((Message.objects.count(), Meeting.objects.count(), Alarm.objects.filter(kind='alarm').count()), (1, 1, 1))
        self.assertEqual(Alarm.objects.count(), 5)
        self.assertEqual(first.meetings[0].starts_at_dt, datetime(2026, 9, 13, 15))
        self.assertEqual(Alarm.objects.filter(kind='heads_up').get().remind_at_dt, datetime(2026, 9, 13, 14, 45))
        self.assertEqual(Alarm.objects.filter(kind='alarm').get().remind_at_dt, datetime(2026, 9, 13, 15))

    def test_meeting_details_include_full_captured_message_and_evidence(self):
        self.pref.auto_alarm = False
        self.pref.save()
        body = 'Defense tomorrow at 3pm. ' + ('Please read the full agenda. ' * 12)
        result = self.ingest(body=body, external_id='long-message')
        self.client.force_login(self.user)
        meeting = next(item for item in self.client.get('/api/inbox/').json()['meetings']
                       if item['id'] == result.meetings[0].id)
        self.assertEqual(meeting['original_message'], body)
        self.assertEqual(meeting['source_evidence'][0]['body'], body)

    def test_complete_whatsapp_bubble_repairs_saved_preview(self):
        self.pref.trigger_keywords = 'class'
        self.pref.auto_alarm = False
        self.pref.save()
        now = local_now()
        preview = 'Class tomorrow at 3pm. Do well to'
        full = preview + ' prepare for the practical exercise.'
        first = ingest_message(user=self.user, source='whatsapp', sender='Olajireyy',
                               body=preview, received_at=now, now=now,
                               external_id='preview-id', capture_status='preview',
                               capture_source='preview')
        self.client.force_login(self.user)
        preview_log = self.client.get('/api/history/').json()['messages'][0]
        self.assertEqual(preview_log['capture_status'], 'preview')
        second = ingest_message(user=self.user, source='whatsapp', sender='Olajireyy',
                                body=full, received_at=now, now=now,
                                external_id='bubble-id')
        self.assertEqual(second.message.id, first.message.id)
        self.assertEqual((Message.objects.count(), Meeting.objects.count()), (1, 1))
        self.assertEqual(Meeting.objects.get().original_message, full)
        self.assertEqual(Message.objects.get().body, full)
        self.assertEqual(Message.objects.get().capture_status, 'full')
        self.assertEqual(Message.objects.get().capture_source, 'bubble')
        full_log = self.client.get('/api/history/').json()['messages'][0]
        self.assertEqual((full_log['id'], full_log['body'], full_log['capture_status']),
                         (first.message.id, full, 'full'))
        inbox_meeting = self.client.get('/api/inbox/').json()['meetings'][0]
        self.assertEqual((inbox_meeting['id'], inbox_meeting['original_message'], inbox_meeting['capture_status']),
                         (first.meetings[0].id, full, 'full'))
        self.assertEqual(self.client.post(f'/api/inbox/confirm/{inbox_meeting["id"]}/').status_code, 200)
        upcoming = self.client.get('/api/upcoming/').json()['meetings']
        scheduled = next(item for item in upcoming if item['id'] == inbox_meeting['id'])
        self.assertEqual((scheduled['status'], scheduled['original_message']), ('confirmed', full))

    def test_full_whatsapp_bubble_upgrades_review_preview_in_place(self):
        self.pref.trigger_keywords = 'class'
        self.pref.save()
        preview = 'Class tomorrow at 3pm. Do well to'
        saved = Message.objects.create(user=self.user, source='whatsapp', sender='Olajireyy',
                                       body=preview, received_at=self.now.isoformat(),
                                       capture_status='preview', capture_source='preview')
        self.assertEqual(saved.extracted_meetings.count(), 0)
        full = preview + ' prepare for the class exercise.'
        recovered = ingest_message(user=self.user, source='whatsapp', sender='Olajireyy',
                                   body=full, received_at=self.now, now=self.now,
                                   external_id='complete-bubble')
        self.assertEqual(recovered.message.id, saved.id)
        self.assertEqual(Message.objects.count(), 1)
        saved.refresh_from_db()
        self.assertEqual((saved.body, saved.capture_status), (full, 'full'))
        self.assertEqual(len(recovered.meetings), 1)

    def test_trailing_message_word_is_not_mistaken_for_whatsapp_author(self):
        self.assertEqual(
            strip_whatsapp_trailing_author('Looking forward', sender='Recruiter'),
            'Looking forward',
        )
        self.assertEqual(
            strip_whatsapp_trailing_author('Class tomorrow at 7pm ~Olajireyy', sender='Olajireyy'),
            'Class tomorrow at 7pm',
        )

    def test_whatsapp_author_and_group_chrome_stay_out_of_payload(self):
        sender, body, group = sanitize_whatsapp_capture(
            'TechSpace Community',
            'TECHSPACE GENERAL ~Cappuccino\n: \nClass tomorrow at 7pm. Do well to prepare.',
            'TECHSPACE GENERAL',
        )
        self.assertEqual((sender, body, group),
                         ('Cappuccino', 'Class tomorrow at 7pm. Do well to prepare.', 'TECHSPACE GENERAL'))
        sender, body, group = sanitize_whatsapp_capture(
            'THE BOYS', '©rboy Collins\n: \nClass tomorrow at 7pm ©rboy',
        )
        self.assertEqual((sender, body, group),
                         ('©rboy Collins', 'Class tomorrow at 7pm', 'THE BOYS'))
        self.assertEqual(sanitize_whatsapp_capture('Olajireyy',
                         'Hello Olajireyy, class tomorrow at 7pm')[1],
                         'Hello Olajireyy, class tomorrow at 7pm')

    def test_uncertain_rule_match_is_saved_for_review_without_alarm(self):
        self.pref.trigger_keywords = 'session'
        self.pref.save()
        body = 'Project sesion tomorrow at 3pm'
        result = self.ingest(body=body, external_id='typo-review')
        self.assertIsNotNone(result.message)
        self.assertEqual(result.message.body, body)
        self.assertEqual(result.meetings, [])
        self.assertEqual((Meeting.objects.count(), Alarm.objects.count()), (0, 0))
        self.assertIn('may be about a project session', result.message.review_details['reason'])
        self.assertIn('could not be sure “sesion” means “session”', result.message.review_details['blocker'])
        self.assertTrue(any('Date clue:' in clue for clue in result.message.review_details['clues']))
        self.assertTrue(any('Time clue:' in clue for clue in result.message.review_details['clues']))
        self.client.force_login(self.user)
        stats = self.client.get('/api/dashboard/stats/').json()
        self.assertEqual(stats['needs_review_count'], 1)
        self.assertEqual(stats['needs_review_messages'][0]['body'], body)
        self.ingest(body='Project sessions tomorrow at 4pm', external_id='exact-session')
        review = self.client.get('/api/history/?filter=review').json()
        self.assertEqual([item['body'] for item in review['messages']], [body])
        self.assertEqual(review['messages'][0]['review_details'], result.message.review_details)
        result.message.review_details = {}
        result.message.save(update_fields=['review_details'])
        older_review = self.client.get('/api/history/?filter=review').json()['messages'][0]
        self.assertIn('may be about a project session', older_review['review_details']['reason'])
        self.assertEqual(older_review['review_details']['basis'], 'current_rules')

    def test_review_message_can_be_approved_once_after_editing_details(self):
        self.pref.trigger_keywords = 'session'
        self.pref.save()
        result = self.ingest(body='Project sesion tomorrow at 3pm', external_id='review-approval')
        self.client.force_login(self.user)
        counts = self.client.get('/api/inbox/count/').json()
        self.assertEqual((counts['pending_count'], counts['needs_review_count']), (0, 1))

        proposal_url = f'/api/history/{result.message.id}/approve-meeting/'
        proposal = self.client.get(proposal_url).json()
        self.assertEqual(proposal['title'], 'Session')
        self.assertEqual(proposal['starts_at'], '2026-09-13T15:00')

        future = (datetime.now() + timedelta(days=2)).strftime('%Y-%m-%dT%H:%M')
        details = {'title': 'Project Session', 'starts_at': future, 'location': 'Fidelity Bank'}
        response = self.client.post(proposal_url, data=json.dumps(details), content_type='application/json',
                                    HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 201)
        meeting = Meeting.objects.get(id=response.json()['meeting_id'])
        self.assertEqual(meeting.status, 'pending')
        self.assertEqual(meeting.source_message_id, result.message.id)
        self.assertEqual(meeting.match_status, 'manual')
        self.assertEqual(meeting.evidence.get().decision, 'manual')
        self.assertEqual(Alarm.objects.count(), 0)
        self.assertEqual(self.client.get('/api/inbox/count/').json()['needs_review_count'], 0)
        self.assertEqual(self.client.get('/api/history/?filter=review').json()['messages'], [])
        self.assertEqual(self.client.post(proposal_url, data=json.dumps(details), content_type='application/json',
                                          HTTP_X_REQUESTED_WITH='XMLHttpRequest').status_code, 409)

        self.client.post(f'/api/inbox/confirm/{meeting.id}/', HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        meeting.refresh_from_db()
        self.assertEqual(meeting.status, 'confirmed')
        self.assertEqual(meeting.review_outcome, '')
        self.assertEqual(Alarm.objects.filter(kind='alarm').count(), 1)
        self.assertEqual(Alarm.objects.count(), 5)

    def test_review_approval_rejects_past_time_and_other_users_message(self):
        self.pref.trigger_keywords = 'session'
        self.pref.save()
        result = self.ingest(body='Project sesion tomorrow at 3pm', external_id='review-guard')
        self.client.force_login(self.user)
        url = f'/api/history/{result.message.id}/approve-meeting/'
        response = self.client.post(url, data=json.dumps({
            'title': 'Session', 'starts_at': '2020-01-01T12:00', 'location': '',
        }), content_type='application/json', HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Meeting.objects.count(), 0)
        other = User.objects.create_user('other-reviewer')
        self.client.force_login(other)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_distinct_events_at_same_time_are_not_merged(self):
        first = self.ingest(external_id='first').meetings[0]
        different = ExtractedMeeting('Football training', first.starts_at_dt, 'whatsapp', 'Football training')
        with patch('dashboard.services.extract_meetings', return_value=[different]):
            self.ingest(body='Football training', external_id='second')
        self.assertEqual(Meeting.objects.count(), 2)

    def test_message_ids_are_scoped_by_account_and_user(self):
        self.ingest()
        self.ingest(source='email:2')
        other = User.objects.create_user('second')
        UserPreference.objects.create(user=other, trigger_keywords='defense')
        self.ingest(user=other)
        self.assertEqual(Message.objects.count(), 3)

    def test_alarm_failure_rolls_back_message_and_event(self):
        with patch('dashboard.services.schedule_reminder', side_effect=RuntimeError('failure')):
            with self.assertRaises(RuntimeError):
                self.ingest()
        self.assertEqual(Message.objects.count(), 0)
        self.assertEqual(Meeting.objects.count(), 0)

    def test_historical_relative_message_does_not_shift_to_today(self):
        result = self.ingest(received_at=self.now - timedelta(days=5))
        self.assertEqual(result.meetings[0].starts_at_dt, datetime(2026, 9, 8, 15))
        self.assertEqual(result.meetings[0].status, 'pending')
        self.assertEqual(Alarm.objects.count(), 0)

    def test_event_inside_lead_time_gets_start_time_alarm(self):
        result = self.ingest(body='Meeting in 5 minutes')
        self.assertEqual(result.meetings[0].starts_at_dt, self.now + timedelta(minutes=5))
        self.assertEqual(Alarm.objects.get().remind_at_dt, self.now + timedelta(minutes=5))

    def test_invalid_clock_is_kept_as_message_without_alarm(self):
        result = self.ingest(body='Defense tomorrow at 99pm')
        self.assertIsNotNone(result.message)
        self.assertEqual(result.meetings, [])

    def test_date_only_question_is_kept_for_review_without_event(self):
        self.pref.trigger_keywords = 'meeting, defense, webinar'
        self.pref.save()
        result = self.ingest(
            body="Glad to hear that, hope you’ll attend today’s webinar?",
            external_id='date-only-webinar',
        )
        self.assertIsNotNone(result.message)
        self.assertEqual(result.meetings, [])
        self.assertEqual(Alarm.objects.count(), 0)

    def test_whatsapp_ui_noise_and_casual_chat_are_not_logged(self):
        self.pref.trigger_keywords = 'discussion, meeting, call'
        self.pref.save()
        typing = ingest_whatsapp_message(
            self.user.pk, 'Squad Hackathon 3.0',
            'Discussion Group ~\u202fCE is typing�', sent_at=self.now,
        )
        casual = ingest_whatsapp_message(
            self.user.pk, 'Squad Hackathon 3.0',
            'Discussion Group ~keli Chris\n: \nNeed help with sum? ~keli', sent_at=self.now,
        )
        phone_call = ingest_whatsapp_message(
            self.user.pk, 'Courier', 'Please call me on WhatsApp instead', sent_at=self.now,
        )
        self.assertIsNone(typing.message)
        self.assertIsNone(casual.message)
        self.assertIsNone(phone_call.message)
        self.assertEqual(Message.objects.count(), 0)

    def test_whatsapp_preview_is_cleaned_at_ingestion_boundary(self):
        self.pref.trigger_keywords = 'class'
        self.pref.save()
        result = ingest_whatsapp_message(
            self.user.pk, 'Squad Hackathon 3.0',
            'Discussion Group ~Asher\n: \nPython class starts Oct 1st ~Asher',
            group_name='', sent_at=self.now,
        )
        self.assertIsNotNone(result.message)
        self.assertEqual(result.message.sender, 'Asher')
        self.assertEqual(result.message.group_name, 'Squad Hackathon 3.0')
        self.assertEqual(result.message.body, 'Python class starts Oct 1st')

    def test_whatsapp_split_clock_preview_is_reassembled(self):
        self.pref.trigger_keywords = 'scheduled, standup'
        self.pref.auto_alarm = False
        self.pref.save()
        result = ingest_whatsapp_message(
            self.user.pk,
            'We have scheduled 10',
            '30am today stand-up with Fidelity bank',
            group_name='Olajireyy',
            sent_at=datetime(2026, 9, 15, 9, 44),
            external_id='split-clock-preview',
        )
        self.assertEqual(result.message.body, 'We have scheduled 10:30am today stand-up with Fidelity bank')
        self.assertEqual(result.message.sender, '')
        self.assertEqual(result.message.group_name, 'Olajireyy')
        self.assertEqual(len(result.meetings), 1)
        self.assertEqual(result.meetings[0].title, 'Stand-up')
        self.assertEqual(result.meetings[0].group_display, 'Olajireyy')
        self.assertEqual(result.meetings[0].source_caption, 'In Olajireyy')
        self.assertEqual(result.meetings[0].starts_at_dt, datetime(2026, 9, 15, 10, 30))

    def test_alarm_title_keeps_event_phrase_and_shows_sender_separately(self):
        self.pref.trigger_keywords = 'project review'
        self.pref.save()
        result = ingest_whatsapp_message(
            self.user.pk, 'Ada', 'Project review with the team tomorrow at 8:30pm',
            sent_at=datetime.now(), external_id='project-review-title',
        )
        self.assertEqual(len(result.meetings), 1)
        meeting = result.meetings[0]
        self.assertEqual(meeting.title, 'Project review with the team')
        self.assertEqual(meeting.source_caption, 'From Ada')
        self.client.force_login(self.user)
        alarms = self.client.get('/api/alarms/').json()['alarms']
        self.assertTrue(any(row['title'] == meeting.title and row['source_caption'] == 'From Ada'
                            and row['source_excerpt'] == 'Project review with the team tomorrow at 8:30pm'
                            for row in alarms))
        Alarm.objects.filter(meeting=meeting, kind='alarm').update(remind_at=datetime.now(dt_timezone.utc))
        due = self.client.get('/api/alarms/due/').json()['due_alarms']
        self.assertTrue(any(row['source_excerpt'] == 'Project review with the team tomorrow at 8:30pm' for row in due))

    def test_alarm_source_caption_includes_group_and_sender(self):
        self.pref.trigger_keywords = 'project review'
        self.pref.save()
        result = ingest_whatsapp_message(
            self.user.pk, 'Ada', 'Project review with the team tomorrow at 8:30pm',
            group_name='Project Team', sent_at=datetime.now(), external_id='project-review-group',
        )
        self.assertEqual(result.meetings[0].source_caption, 'From Ada in Project Team')

    def test_whatsapp_replay_is_deduplicated_but_other_group_is_preserved(self):
        self.pref.trigger_keywords = 'meeting'
        self.pref.save()
        first = ingest_whatsapp_message(
            self.user.pk, 'Mariam', 'Meeting tomorrow at 3pm',
            group_name='CSC 392', sent_at=self.now,
        )
        replay = ingest_whatsapp_message(
            self.user.pk, 'Mariam', 'Meeting tomorrow at 3pm',
            group_name='CSC 392', sent_at=self.now + timedelta(minutes=20),
        )
        other_group = ingest_whatsapp_message(
            self.user.pk, 'Mariam', 'Meeting tomorrow at 3pm',
            group_name='CSC 394', sent_at=self.now + timedelta(minutes=20),
        )
        self.assertTrue(replay.duplicate)
        self.assertEqual(replay.message.pk, first.message.pk)
        self.assertEqual(Message.objects.count(), 2)
        self.assertEqual(other_group.message.group_name, 'CSC 394')

    def test_legacy_settings_page_redirects_to_frontend(self):
        self.client.force_login(self.user)
        response = self.client.get('/settings/')
        self.assertRedirects(
            response, 'http://localhost:5173/settings',
            fetch_redirect_response=False,
        )

    def test_accuracy_uses_explicit_reviews_and_no_baseline_score(self):
        self.client.force_login(self.user)
        automatic = self.ingest(external_id='automatic').meetings[0]
        self.assertEqual(automatic.review_outcome, '')
        empty_stats = self.client.get('/api/dashboard/stats/').json()['accuracy']
        self.assertIsNone(empty_stats['rate'])
        self.assertEqual(empty_stats['display'], '—')

        self.pref.auto_alarm = False
        self.pref.save()
        review_now = local_now()
        review_items = [
            ExtractedMeeting('Accepted defense', review_now + timedelta(days=1, hours=1), 'email', 'accepted'),
            ExtractedMeeting('Defense draft', review_now + timedelta(days=1, hours=2), 'email', 'corrected'),
            ExtractedMeeting('Rejected defense', review_now + timedelta(days=1, hours=3), 'email', 'rejected'),
        ]
        with patch('dashboard.services.extract_meetings', return_value=[review_items[0]]):
            accepted = self.ingest(body='Accepted defense', external_id='accepted', now=review_now, received_at=review_now).meetings[0]
        with patch('dashboard.services.extract_meetings', return_value=[review_items[1]]):
            corrected = self.ingest(body='Defense draft', external_id='corrected', now=review_now, received_at=review_now).meetings[0]
        with patch('dashboard.services.extract_meetings', return_value=[review_items[2]]):
            rejected = self.ingest(body='Rejected defense', external_id='rejected', now=review_now, received_at=review_now).meetings[0]
        self.client.post(f'/api/inbox/confirm/{accepted.pk}/', {}, content_type='application/json')
        self.client.post(
            f'/api/meeting/edit/{corrected.pk}/',
            {'title': 'Corrected defense'},
            content_type='application/json',
        )
        self.client.post(f'/api/inbox/dismiss/{rejected.pk}/', {}, content_type='application/json')

        accuracy = self.client.get('/api/dashboard/stats/').json()['accuracy']
        self.assertEqual(accuracy['accepted'], 1)
        self.assertEqual(accuracy['corrected'], 1)
        self.assertEqual(accuracy['rejected'], 1)
        self.assertEqual(accuracy['rate'], 33.3)

    def test_dashboard_omits_ended_events_from_active_timeline(self):
        self.client.force_login(self.user)
        now = datetime.now()
        Meeting.objects.create(
            user=self.user, title='Already ended', source='email:1', status='confirmed',
            starts_at=(now - timedelta(hours=2)).isoformat(),
        )
        Meeting.objects.create(
            user=self.user, title='Still upcoming', source='email:1', status='confirmed',
            starts_at=(now + timedelta(hours=2)).isoformat(),
        )

        timeline = self.client.get('/api/dashboard/stats/').json()['today_timeline']
        titles = [item['title'] for item in timeline]
        self.assertIn('Still upcoming', titles)
        self.assertNotIn('Already ended', titles)
        completed = self.client.get('/api/upcoming/?section=completed').json()['meetings']
        self.assertIn('Already ended', [m['title'] for m in completed])

    def test_strong_duplicate_merges_sources(self):
        now = local_now()
        start = now + timedelta(hours=3)
        extracted = ExtractedMeeting('CSC 392 defense', start, 'whatsapp', 'message')
        with patch('dashboard.services.extract_meetings', return_value=[extracted]):
            first = ingest_message(user=self.user, source='whatsapp', sender='Mariam', body='CSC 392 defense',
                                   received_at=now, now=now, external_id='duplicate-1')
            second = ingest_message(user=self.user, source='whatsapp', sender='Class rep', body='CSC 392 defense',
                                    received_at=now, now=now, external_id='duplicate-2')
        self.assertEqual(Meeting.objects.count(), 1)
        meeting = second.meetings[0]
        self.assertEqual(meeting.pk, first.meetings[0].pk)
        self.assertEqual((meeting.match_status, meeting.source_count, meeting.evidence.count()), ('merged', 2, 2))
        self.client.force_login(self.user)
        self.assertEqual(self.client.get('/api/inbox/count/').json()['needs_review_count'], 0)
        self.assertEqual(self.client.get('/api/history/?filter=review').json()['messages'], [])
        history = self.client.get('/api/history/').json()['messages']
        self.assertTrue(next(item for item in history if item['id'] == second.message.id)['has_meeting'])
        self.assertEqual(self.client.get(
            f'/api/history/{second.message.id}/approve-meeting/'
        ).status_code, 409)

    def test_generic_same_time_waits_for_duplicate_review(self):
        now = local_now()
        start = now + timedelta(hours=3)
        with patch('dashboard.services.extract_meetings', return_value=[ExtractedMeeting('Meeting', start, 'whatsapp', 'message')]):
            first = ingest_message(user=self.user, source='whatsapp', sender='Mariam', body='Meeting at 3',
                                   received_at=now, now=now, external_id='possible-1')
            second = ingest_message(user=self.user, source='whatsapp', sender='Tunde', body='Meeting at 3',
                                    received_at=now, now=now, external_id='possible-2')
        candidate = second.meetings[0]
        self.assertEqual((Meeting.objects.count(), candidate.match_status, candidate.status), (2, 'possible_duplicate', 'pending'))
        self.assertEqual(candidate.related_meeting_id, first.meetings[0].id)

        self.client.force_login(self.user)
        response = self.client.post(f'/api/inbox/merge/{candidate.id}/', {}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        merged = Meeting.objects.get()
        self.assertEqual((merged.match_status, merged.source_count, merged.evidence.count()), ('merged', 2, 2))

    def test_different_events_at_same_start_are_flagged_as_clash(self):
        now = local_now()
        start = now + timedelta(hours=3)
        with patch('dashboard.services.extract_meetings', return_value=[ExtractedMeeting('Database viva', start, 'email', 'message')]):
            first = ingest_message(user=self.user, source='email:1', sender='Lecturer', body='Database viva',
                                   received_at=now, now=now, external_id='clash-1')
        with patch('dashboard.services.extract_meetings', return_value=[ExtractedMeeting('Football training', start, 'whatsapp', 'message')]):
            second = ingest_message(user=self.user, source='whatsapp', sender='Coach', body='Football training',
                                    received_at=now, now=now, external_id='clash-2')
        first.meetings[0].refresh_from_db()
        self.assertEqual((first.meetings[0].match_status, second.meetings[0].match_status), ('conflict', 'conflict'))
        self.assertEqual(second.meetings[0].status, 'pending')
        self.client.force_login(self.user)
        inbox = self.client.get('/api/inbox/').json()['meetings']
        candidate = next(item for item in inbox if item['id'] == second.meetings[0].id)
        other = candidate['related_meeting']
        self.assertEqual((other['id'], other['title'], other['sender'], other['original_message']),
                         (first.meetings[0].id, 'Database viva', 'Lecturer', 'Database viva'))
        self.assertEqual((other['status'], other['starts_at_display']), ('confirmed', candidate['starts_at_display']))
        self.assertEqual(candidate['source_evidence'][0]['message_id'], second.message.id)

        self.assertEqual(self.client.post(f'/api/inbox/confirm/{candidate["id"]}/').status_code, 200)
        self.assertEqual(Meeting.objects.get(id=candidate['id']).status, 'confirmed')
        self.assertEqual(Meeting.objects.get(id=other['id']).status, 'confirmed')
        self.assertEqual(self.client.post(f'/api/inbox/dismiss/{other["id"]}/').status_code, 200)
        self.assertEqual(Meeting.objects.get(id=candidate['id']).status, 'confirmed')
        self.assertEqual(Meeting.objects.get(id=other['id']).status, 'dismissed')

    def test_explicit_reschedule_updates_existing_event_and_keeps_evidence(self):
        now = local_now()
        original_start = now + timedelta(hours=3)
        new_start = now + timedelta(hours=5)
        with patch('dashboard.services.extract_meetings', return_value=[ExtractedMeeting('CSC 392 defense', original_start, 'email', 'message')]):
            first = ingest_message(user=self.user, source='email:1', sender='Lecturer', body='CSC 392 defense',
                                   received_at=now, now=now, external_id='update-1')
        with patch('dashboard.services.extract_meetings', return_value=[ExtractedMeeting('CSC 392 defense', new_start, 'email', 'message')]):
            second = ingest_message(user=self.user, source='email:1', sender='Lecturer',
                                    body='CSC 392 defense has been rescheduled to the new time',
                                    received_at=now, now=now, external_id='update-2')
        updated = second.meetings[0]
        self.assertEqual(updated.pk, first.meetings[0].pk)
        self.assertEqual(updated.match_status, 'updated')
        self.assertEqual(updated.starts_at_dt, new_start)
        self.assertEqual(updated.evidence.count(), 2)

    def test_whatsapp_preferences_refresh_per_message(self):
        # Adapter only: no Playwright connection or live messages.
        stamp = local_now()
        result = ingest_whatsapp_message(self.user.pk, 'Supervisor', 'Defense tomorrow at 3pm',
                                          sent_at=stamp, external_id='wa1')
        self.assertEqual(len(result.meetings), 1)
        self.pref.trigger_keywords = 'appointment'
        self.pref.save()
        result = ingest_whatsapp_message(self.user.pk, 'Supervisor', 'Defense tomorrow at 3pm',
                                          sent_at=stamp, external_id='wa2')
        self.assertIsNone(result.message)

    def test_manual_api_aliases_share_ingestion(self):
        self.client.force_login(self.user)
        for url in ['/scan/message/', '/api/scan/text/']:
            response = self.client.post(url, {'text': 'Defense tomorrow at 3pm'}, content_type='application/json')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['extracted_count'], 1)
        self.assertEqual(Message.objects.count(), 2)

    def test_edit_pending_event_does_not_create_alarm(self):
        self.client.force_login(self.user)
        self.pref.auto_alarm = False
        self.pref.save()
        event = self.ingest(now=local_now(), received_at=local_now()).meetings[0]
        response = self.client.post(f'/api/meeting/edit/{event.pk}/',
                                    {'title': 'Edited defense'}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Alarm.objects.count(), 0)

    def test_invalid_edit_is_rejected_before_mutation(self):
        self.client.force_login(self.user)
        event = self.ingest(now=local_now(), received_at=local_now()).meetings[0]
        for value in ['nonsense', 123, '']:
            response = self.client.post(f'/api/meeting/edit/{event.pk}/',
                {'title': 'Should not save', 'starts_at': value}, content_type='application/json')
            self.assertEqual(response.status_code, 400)
        event.refresh_from_db()
        self.assertNotEqual(event.title, 'Should not save')


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class EmailScanTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('email')
        self.pref = UserPreference.objects.create(user=self.user, trigger_keywords='defense', auto_alarm=True)
        self.account = EmailAccount.objects.create(user=self.user, name='Personal', host='imap.example.test',
            email='test@example.test', password='test-only', imap_uid_validity='123', imap_last_uid=5)
        self.morning = local_now().replace(hour=9, minute=0, second=0, microsecond=0)
        self.raw = RawEmail('Supervisor', 'Defense', 'Tomorrow at 3pm', self.morning, '123:6')
        self.batch = EmailBatch('123', 6, [self.raw])

    def test_password_is_encrypted_at_rest_and_decrypts_for_imap(self):
        self.account.refresh_from_db()
        self.assertTrue(self.account.password.startswith('cue:v1:'))
        self.assertNotIn('test-only', self.account.password)
        self.assertEqual(self.account.decrypted_password, 'test-only')

    def test_cursor_and_idempotency(self):
        with patch('dashboard.services.local_now', return_value=self.morning), \
             patch('dashboard.email_scanner.fetch_email_batch', return_value=self.batch):
            self.assertEqual(scan_account(self.account), 1)
            self.account.refresh_from_db()
            self.assertEqual(self.account.imap_last_uid, 6)
            self.assertEqual(scan_account(self.account), 0)
        self.assertEqual(Alarm.objects.filter(kind='alarm').count(), 1)
        self.assertEqual(Alarm.objects.count(), 5)

    def test_cursor_stays_put_after_storage_failure(self):
        with patch('dashboard.email_scanner.fetch_email_batch', return_value=self.batch), \
             patch('dashboard.email_scanner.ingest_message', side_effect=RuntimeError('storage unavailable')):
            with self.assertRaises(RuntimeError):
                scan_account(self.account)
        self.account.refresh_from_db()
        self.assertEqual(self.account.imap_last_uid, 5)
        self.assertIsNone(self.account.last_scanned_at)

    def test_retry_after_partially_committed_batch(self):
        another = RawEmail('Supervisor', 'Defense', 'Tomorrow at 4pm', self.morning, '123:7')
        batch = EmailBatch('123', 7, [self.raw, another])
        def failing_ingest(**kwargs):
            if kwargs['external_id'] == '123:7':
                raise RuntimeError('interrupted')
            return ingest_message(**kwargs)
        with patch('dashboard.services.local_now', return_value=self.morning), \
             patch('dashboard.email_scanner.fetch_email_batch', return_value=batch), \
             patch('dashboard.email_scanner.ingest_message', side_effect=failing_ingest):
            with self.assertRaises(RuntimeError):
                scan_account(self.account)
        self.assertEqual(Message.objects.count(), 1)
        with patch('dashboard.services.local_now', return_value=self.morning), \
             patch('dashboard.email_scanner.fetch_email_batch', return_value=batch):
            self.assertEqual(scan_account(self.account), 1)
        self.assertEqual((Message.objects.count(), Meeting.objects.count(), Alarm.objects.filter(kind='alarm').count()), (2, 2, 2))
        self.assertEqual(Alarm.objects.count(), 10)

    def test_adopts_exact_legacy_email_without_duplicate(self):
        old = Message.objects.create(user=self.user, source='email:Personal', sender=self.raw.sender,
            subject=self.raw.subject, body=self.raw.body, received_at=self.raw.received_at.isoformat(), processed=1)
        with patch('dashboard.email_scanner.fetch_email_batch', return_value=self.batch):
            self.assertEqual(scan_account(self.account), 0)
        old.refresh_from_db()
        self.assertTrue(old.ingestion_key)
        self.assertEqual(Message.objects.count(), 1)

    def test_failed_account_does_not_stop_other_accounts(self):
        other = EmailAccount.objects.create(user=self.user, host='imap.example.test', email='two@example.test')
        with patch('dashboard.email_scanner.scan_account', side_effect=[RuntimeError('offline'), 2]):
            found, errors = scan_accounts(self.user)
        self.assertEqual(found, 2)
        self.assertEqual(errors, [self.account.pk])

    def test_single_worker_tick(self):
        with patch('dashboard.management.commands.cue_worker.worker_tick', return_value=(2, [])) as tick:
            call_command('cue_worker', once=True, stdout=StringIO())
            tick.assert_called_once()

    def test_single_worker_tick_reports_failure(self):
        with patch('dashboard.management.commands.cue_worker.worker_tick', return_value=(0, [1])):
            with self.assertRaises(CommandError):
                call_command('cue_worker', once=True, stdout=StringIO())

    def test_whatsapp_native_message_edit_updates_meeting_and_reschedules_alarms(self):
        now = local_now()
        original_start = now + timedelta(hours=2)
        edited_start = now + timedelta(hours=4)

        # 1. Sender sends initial WhatsApp message -> confirmed meeting & alarm created
        with patch('dashboard.services.extract_meetings', return_value=[ExtractedMeeting('CSC 401 Project Sync', original_start, 'whatsapp', 'message')]):
            first = ingest_whatsapp_message(
                self.user.pk, 'Project Lead', 'CSC 401 Project Sync at 2pm',
                group_name='CSC 401 Group', sent_at=now, external_id='wa-msg-101'
            )
        self.assertEqual(len(first.meetings), 1)
        meeting = first.meetings[0]
        self.assertEqual(meeting.status, 'confirmed')
        self.assertEqual(meeting.starts_at_dt, original_start)
        original_alarm = meeting.alarms.filter(kind='alarm').first()
        self.assertIsNotNone(original_alarm)
        self.assertEqual(original_alarm.remind_at_dt, original_start)

        # 2. Sender edits the message on WhatsApp (same message ID, is_edit=True)
        with patch('dashboard.services.extract_meetings', return_value=[ExtractedMeeting('CSC 401 Project Sync', edited_start, 'whatsapp', 'message')]):
            edited = ingest_whatsapp_message(
                self.user.pk, 'Project Lead', 'CSC 401 Project Sync at 4pm',
                group_name='CSC 401 Group', sent_at=now + timedelta(minutes=5),
                external_id='wa-msg-101', is_edit=True
            )
        self.assertEqual(len(edited.meetings), 1)
        updated_meeting = edited.meetings[0]
        self.assertEqual(updated_meeting.pk, meeting.pk)
        self.assertEqual(updated_meeting.match_status, 'updated')
        self.assertEqual(updated_meeting.starts_at_dt, edited_start)

        # 3. Verify alarm was rescheduled to the new edited start time
        updated_alarm = updated_meeting.alarms.filter(kind='alarm').first()
        self.assertIsNotNone(updated_alarm)
        self.assertEqual(updated_alarm.remind_at_dt, edited_start)
        # Message body was updated
        saved_msg = Message.objects.get(ingestion_key=meeting.source_message.ingestion_key)
        self.assertIn('4pm', saved_msg.body)

    def test_rigid_matching_rejects_reschedule_from_unrelated_sender_without_link(self):
        now = local_now()
        original_start = now + timedelta(hours=3)
        rescheduled_time = now + timedelta(hours=6)

        # First meeting from Alice in Study Group A
        with patch('dashboard.services.extract_meetings', return_value=[ExtractedMeeting('Data Structures Review', original_start, 'whatsapp', 'message')]):
            first = ingest_whatsapp_message(
                self.user.pk, 'Alice', 'Data Structures Review at 3pm',
                group_name='Study Group A', sent_at=now, external_id='alice-1'
            )
        first_meeting = first.meetings[0]

        # Reschedule message from Bob in unrelated chat without common join URL
        with patch('dashboard.services.extract_meetings', return_value=[ExtractedMeeting('Data Structures Review', rescheduled_time, 'whatsapp', 'message')]):
            second = ingest_whatsapp_message(
                self.user.pk, 'Bob', 'Data Structures Review rescheduled to 6pm',
                group_name='Random Chat B', sent_at=now, external_id='bob-1'
            )
        second_meeting = second.meetings[0]

        # Rigid matching: Bob cannot hijack Alice's meeting -> must be distinct
        self.assertNotEqual(second_meeting.pk, first_meeting.pk)
        self.assertEqual(second_meeting.match_status, 'unique')
        first_meeting.refresh_from_db()
        self.assertEqual(first_meeting.starts_at_dt, original_start)

    def test_rigid_matching_protects_manually_edited_meeting(self):
        now = local_now()
        original_start = now + timedelta(hours=2)
        new_start = now + timedelta(hours=5)

        # Ingest meeting
        with patch('dashboard.services.extract_meetings', return_value=[ExtractedMeeting('Lab Session', original_start, 'whatsapp', 'message')]):
            result = ingest_whatsapp_message(
                self.user.pk, 'Lab Tech', 'Lab Session at 2pm',
                group_name='CS Dept', sent_at=now, external_id='lab-1'
            )
        meeting = result.meetings[0]

        # User manually customized the meeting in Cue
        meeting.is_edited = True
        meeting.save()

        # Follow-up announcement says meeting moved
        with patch('dashboard.services.extract_meetings', return_value=[ExtractedMeeting('Lab Session', new_start, 'whatsapp', 'message')]):
            second = ingest_whatsapp_message(
                self.user.pk, 'Lab Tech', 'Lab Session moved to 5pm',
                group_name='CS Dept', sent_at=now, external_id='lab-2'
            )

        # Rigid matching protects user's edit -> flags conflict for review, does not overwrite
        conflict_meeting = second.meetings[0]
        self.assertEqual(conflict_meeting.match_status, 'conflict')
        meeting.refresh_from_db()
        self.assertEqual(meeting.starts_at_dt, original_start)
