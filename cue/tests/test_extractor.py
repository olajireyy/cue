import unittest
from datetime import datetime, timedelta, date

from cue.extractor.date_parser import parse_time, parse_date, parse_datetime, parse_datetime_range
from cue.extractor.meeting_parser import extract_meetings, extract_title, extract_location, should_scan, explain_review
from cue.extractor.preferences import UserPreferences


class TestExtractor(unittest.TestCase):
    def setUp(self):
        self.prefs = UserPreferences(
            trigger_keywords=["schedule", "scheduled", "meeting", "standup", "call", "interview", "sync", "zoom", "teams", "lecture", "webinar", "reminder", "deadline", "1:1", "discussion", "training", "meet", "catch up"],
            ignore_keywords=["forwarded", "out of office", "auto-reply"],
            reminder_minutes_before=15,
            auto_alarm=False,
        )

    def test_today_bare_time_entered_in_afternoon_uses_remaining_evening(self):
        reference = datetime(2026, 10, 6, 14)
        for text, hour in [('Meeting today at 8:30', 20), ('Meeting today at 8:30 AM', 8),
                           ('Meeting today at 08:30', 8), ('Meeting today at 8:30 this morning', 8),
                           ('Meeting tomorrow at 8:30', 8)]:
            with self.subTest(text=text):
                start, _ = parse_datetime_range(text, reference_time=reference)
                self.assertEqual(start.hour, hour)
        start, _ = parse_datetime_range('Meeting today at 8:30', reference_time=datetime(2026, 10, 6, 22))
        self.assertEqual(start.date(), reference.date())
        self.assertLess(start, datetime(2026, 10, 6, 22))

    def test_parse_time_12h(self):
        self.assertEqual(parse_time("meeting at 3pm"), (15, 0))
        self.assertEqual(parse_time("call at 9:30 AM"), (9, 30))
        self.assertEqual(parse_time("event at 12:00 pm"), (12, 0))
        self.assertEqual(parse_time("midnight at 12:00 am"), (0, 0))
        self.assertIsNone(parse_time("invalid time 30am"))

    def test_parse_time_24h(self):
        self.assertEqual(parse_time("sync at 14:00 hrs"), (14, 0))
        self.assertEqual(parse_time("standup at 09:30"), (9, 30))
        self.assertEqual(parse_time("interview at 22:00 PM"), (22, 0))

    def test_rule_plural_and_minor_typo(self):
        prefs = UserPreferences(["session"], [])
        for body in ("Project sessions tomorrow at 3pm", "Project session tomorrow at 3pm"):
            with self.subTest(body=body):
                self.assertTrue(should_scan(body, prefs))
                self.assertEqual(len(extract_meetings(body, prefs, reference_time=datetime(2026, 9, 19, 10))), 1)
        typo = "Project sesion tomorrow at 3pm"
        self.assertTrue(should_scan(typo, prefs))
        self.assertEqual(extract_meetings(typo, prefs, reference_time=datetime(2026, 9, 19, 10)), [])
        self.assertFalse(should_scan("The cession documents were filed", prefs))

    def test_rule_word_forms_and_typos_are_review_only(self):
        reference = datetime(2026, 9, 19, 10)
        for rule, message in (
            ("party", "Parties tomorrow at 3pm"),
            ("schedule", "We scheduled tomorrow at 3pm"),
            ("project review", "Project-review tomorrow at 3pm"),
        ):
            with self.subTest(rule=rule, message=message):
                prefs = UserPreferences([rule], [])
                self.assertEqual(len(extract_meetings(message, prefs, reference_time=reference)), 1)
        for rule, message in (
            ("session", "Project sesion tomorrow at 3pm"),
            ("session", "Project sessiom tomorrow at 3pm"),
            ("review", "Project reveiw tomorrow at 3pm"),
            ("project review", "Project reveiw tomorrow at 3pm"),
            ("presentation", "We scheduled a presntaton tomorrow at 3pm"),
        ):
            with self.subTest(rule=rule, message=message):
                prefs = UserPreferences([rule], [])
                self.assertTrue(should_scan(message, prefs))
                self.assertEqual(extract_meetings(message, prefs, reference_time=reference), [])
        mixed = UserPreferences(["schedule", "session"], [])
        message = "We scheduled a sesion tomorrow at 3pm"
        self.assertTrue(should_scan(message, mixed))
        self.assertEqual(extract_meetings(message, mixed, reference_time=reference), [])
        self.assertFalse(should_scan("The presntaton is impressive tomorrow at 3pm", UserPreferences(["presentation"], [])))

    def test_recruiting_interview_24_hour_time_with_pm(self):
        body = (
            "Hi there! Thank you for sharing your resume and project portfolio with our engineering team. "
            "We reviewed your recent work and were thoroughly impressed with your experience building "
            "full-stack applications and real-time backend systems. We believe your background is a "
            "great fit for the Senior Developer role, and we would love to move forward with the next "
            "stage of our hiring process to discuss your technical approach, compensation, and team "
            "expectations in detail. Are you available for a technical interview on Saturday at 22:00 PM? "
            "Please let us know if this time works for you."
        )
        meetings = extract_meetings(body, self.prefs, reference_time=datetime(2026, 9, 19, 10))
        self.assertEqual(len(meetings), 1)
        self.assertEqual(meetings[0].starts_at, datetime(2026, 9, 19, 22))

    def test_review_explanation_describes_possible_event_and_uncertainty(self):
        prefs = UserPreferences(trigger_keywords=['session'], ignore_keywords=[])
        details = explain_review('Project sesion tomorrow at 3pm', prefs,
                                 reference_time=datetime(2026, 9, 12, 10))
        self.assertIn('project session on Sun, Sep 13, 2026 at 3:00 PM', details['reason'])
        self.assertIn('“sesion” may mean “session”', details['clues'][0])
        self.assertIn('could not be sure', details['blocker'])

    def test_review_explanation_distinguishes_invitation_and_missing_time(self):
        prefs = UserPreferences(trigger_keywords=['interview'], ignore_keywords=[])
        invitation = explain_review('Are you available for an intervew tomorrow at 4pm?', prefs,
                                    reference_time=datetime(2026, 9, 12, 10))
        self.assertIn('invitation to an interview', invitation['reason'])
        incomplete = explain_review('Interview tomorrow', prefs,
                                    reference_time=datetime(2026, 9, 12, 10))
        self.assertIn('interview on Sun, Sep 13, 2026', incomplete['reason'])
        self.assertIn('found the date, but the message gives no time', incomplete['blocker'])

    def test_review_explanation_recognizes_application_deadline_without_time(self):
        prefs = UserPreferences(trigger_keywords=['deadline'], ignore_keywords=[])
        body = ('Google Software Engineering Internship 2027\n'
                'A 10-12 week paid internship. Deadline: October 23, 2026. Apply Now.')
        details = explain_review(body, prefs, reference_time=datetime(2026, 9, 22, 10))
        self.assertEqual(details['reason'],
                         'This looks like an application deadline on Fri, Oct 23, 2026.')
        self.assertIn('Date clue: Fri, Oct 23, 2026', details['clues'])
        self.assertFalse(any('Time clue:' in clue for clue in details['clues']))
        self.assertIn('found the date, but the message gives no time of day', details['blocker'])

    def test_recruiting_interview_with_paragraphs_and_looking_forward(self):
        body = (
            "Hi there! Thank you for sharing your resume and project portfolio with our engineering team. "
            "We reviewed your recent work and were thoroughly impressed with your experience building "
            "full-stack applications and real-time backend systems.\n\n"
            "We believe your background is a great fit for the Senior Developer role, and we would love "
            "to move forward with the next stage of our hiring process to discuss your technical approach, "
            "compensation, and team expectations in detail.\n\n"
            "Are you available for a technical interview on Saturday at 22:00 PM? Please let us know if "
            "this time works for you. Looking forward"
        )
        reference = datetime(2026, 9, 21, 7)
        self.assertTrue(should_scan(body, self.prefs))
        meetings = extract_meetings(body, self.prefs, reference_time=reference)
        self.assertEqual(len(meetings), 1)
        self.assertEqual(meetings[0].starts_at, datetime(2026, 9, 26, 22))

    def test_recording_request_does_not_create_meeting(self):
        message = ("Good afternoon @~Happiness I was not able to join the last meeting "
                   "Please can you provide the recording")
        for hour in (10, 16):
            with self.subTest(hour=hour):
                self.assertEqual(extract_meetings(
                    message, self.prefs, source="whatsapp",
                    reference_time=datetime(2026, 9, 14, hour),
                ), [])

    def test_vague_time_of_day_does_not_invent_clock_time(self):
        for phrase in ("morning", "afternoon", "evening", "night", "tonight"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(parse_time("Meeting tomorrow " + phrase))
                self.assertEqual(extract_meetings(
                    "Meeting tomorrow " + phrase, self.prefs,
                    reference_time=datetime(2026, 9, 14, 16),
                ), [])

    def test_greetings_do_not_change_real_meeting_time(self):
        for greeting in ("Good morning", "Good afternoon", "Good evening"):
            with self.subTest(greeting=greeting):
                meetings = extract_meetings(
                    greeting + ", our meeting is tomorrow at 10",
                    self.prefs, reference_time=datetime(2026, 9, 14, 16),
                )
                self.assertEqual(len(meetings), 1)
                self.assertEqual(meetings[0].starts_at, datetime(2026, 9, 15, 10))
        self.assertEqual(parse_time("Meeting tomorrow at 3 in the afternoon"), (15, 0))

    def test_parse_time_prep(self):
        # 'at 10', '@ 3', 'by 6', 'for 4'
        self.assertEqual(parse_time("standup tomorrow at 10"), (10, 0))
        self.assertEqual(parse_time("sync tomorrow at 3"), (15, 0))
        self.assertEqual(parse_time("call tomorrow @ 2"), (14, 0))
        self.assertEqual(parse_time("session tomorrow by 6pm"), (18, 0))

    def test_parse_time_range(self):
        starts_at, ends_at = parse_datetime_range("Team meeting tomorrow from 3pm to 4pm")
        tomorrow = date.today() + timedelta(days=1)
        self.assertIsNotNone(starts_at)
        self.assertIsNotNone(ends_at)
        self.assertEqual(starts_at.hour, 15)
        self.assertEqual(ends_at.hour, 16)
        self.assertEqual(starts_at.day, tomorrow.day)
        self.assertEqual(ends_at.day, tomorrow.day)

    def test_parse_date_relative(self):
        today = date.today()
        self.assertEqual(parse_date("meeting tomorrow"), today + timedelta(days=1))
        self.assertEqual(parse_date("call today"), today)
        self.assertEqual(parse_date("call day after tomorrow"), today + timedelta(days=2))
        self.assertEqual(parse_date("sync next tomorrow"), today + timedelta(days=2))

    def test_parse_date_month_day(self):
        parsed = parse_date("interview on August 20th")
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.month, 8)
        self.assertEqual(parsed.day, 20)

        parsed_sept = parse_date("webinar on Sept 25th")
        self.assertIsNotNone(parsed_sept)
        self.assertEqual(parsed_sept.month, 9)
        self.assertEqual(parsed_sept.day, 25)

    def test_parse_datetime_combined(self):
        dt = parse_datetime("Team sync tomorrow at 3pm")
        self.assertIsNotNone(dt)
        tomorrow = date.today() + timedelta(days=1)
        self.assertEqual(dt.year, tomorrow.year)
        self.assertEqual(dt.month, tomorrow.month)
        self.assertEqual(dt.day, tomorrow.day)
        self.assertEqual(dt.hour, 15)
        self.assertEqual(dt.minute, 0)

    def test_date_without_time_is_not_scheduled(self):
        reference = datetime(2026, 9, 12, 18, 30)
        starts_at, ends_at = parse_datetime_range(
            "Glad to hear that, hope you’ll attend today’s webinar?",
            reference_time=reference,
        )
        self.assertIsNone(starts_at)
        self.assertIsNone(ends_at)
        self.assertEqual(
            extract_meetings(
                "Glad to hear that, hope you’ll attend today’s webinar?",
                self.prefs,
                source="whatsapp",
                reference_time=reference,
            ),
            [],
        )

    def test_extract_schedule_message(self):
        msg = "Here is the schedule for tomorrow at 3pm in room 4"
        meetings = extract_meetings(msg, self.prefs, source="whatsapp")
        self.assertEqual(len(meetings), 1)
        m = meetings[0]
        self.assertIn("schedule", m.title.lower())
        self.assertEqual(m.starts_at.hour, 15)
        self.assertEqual(m.location, "room 4")

    def test_extract_scheduled_message(self):
        msg = "We scheduled a meeting tomorrow at 10am"
        meetings = extract_meetings(msg, self.prefs, source="whatsapp")
        self.assertEqual(len(meetings), 1)
        self.assertEqual(meetings[0].starts_at.hour, 10)

    def test_daily_hyphenated_standup_is_detected(self):
        msg = "We have scheduled 10:30 am daily stand-up with Fidelity bank guys"
        reference = datetime(2026, 9, 15, 9, 0)
        self.assertTrue(should_scan(msg, self.prefs))
        meetings = extract_meetings(msg, self.prefs, source="whatsapp", reference_time=reference)
        self.assertEqual(len(meetings), 1)
        self.assertEqual(meetings[0].title, "Stand-up")
        self.assertEqual(meetings[0].starts_at, datetime(2026, 9, 15, 10, 30))

    def test_extract_meetings(self):
        msg = "Hey team,\nWe have a project standup tomorrow at 3pm in the conference room"
        meetings = extract_meetings(msg, self.prefs, source="whatsapp")
        self.assertEqual(len(meetings), 1)
        m = meetings[0]
        self.assertEqual(m.title, "Stand-up")
        self.assertEqual(m.starts_at.hour, 15)
        self.assertEqual(m.source, "whatsapp")
        self.assertEqual(m.status, "pending")

    def test_extract_meetings_with_url(self):
        msg = "Zoom call tomorrow at 10am: https://zoom.us/j/987654321"
        meetings = extract_meetings(msg, self.prefs, source="email")
        self.assertEqual(len(meetings), 1)
        m = meetings[0]
        self.assertEqual(m.location, "https://zoom.us/j/987654321")

    def test_extract_1_on_1(self):
        msg = "Let's have a 1:1 call tomorrow at 11am"
        meetings = extract_meetings(msg, self.prefs, source="whatsapp")
        self.assertEqual(len(meetings), 1)
        self.assertEqual(meetings[0].starts_at.hour, 11)

    def test_ignore_keywords(self):
        msg = "Forwarded: team meeting tomorrow at 3pm"
        meetings = extract_meetings(msg, self.prefs, source="whatsapp")
        self.assertEqual(len(meetings), 0)

    def test_should_scan_word_boundaries_no_false_positives(self):
        # 'meet' inside 'sweet', 'exam' in 'example', 'test' in 'latest' must NOT trigger scan
        self.assertFalse(should_scan("That is really sweet!", self.prefs))
        self.assertFalse(should_scan("For example, here is a code snippet.", self.prefs))
        self.assertFalse(should_scan("Check the latest release update.", self.prefs))
        self.assertFalse(should_scan("Hey, how are you doing today?", self.prefs))
        self.assertFalse(should_scan("~okcoder", self.prefs))

    def test_should_scan_positive_matches(self):
        self.assertTrue(should_scan("Let's meet tomorrow", self.prefs))
        self.assertTrue(should_scan("Quick standup in 10 mins", self.prefs))
        self.assertTrue(should_scan("Team sync session", self.prefs))
        self.assertTrue(should_scan("Catch up this Friday", self.prefs))
        self.assertTrue(should_scan("Here is the schedule for tomorrow", self.prefs))
        self.assertTrue(should_scan("Training session next Monday", self.prefs))
        self.assertTrue(should_scan("Quick 1:1 tomorrow", self.prefs))


    def test_promotional_digest_emails_ignored(self):
        # Quora Digest
        quora = "Top stories for Jibril\nIron-Rich Foods You Should Add to Your Diet\nTo unsubscribe: https://quora.com/unsubscribe"
        self.assertEqual(len(extract_meetings(quora, self.prefs, source="email", sender="Quora Digest <english-quora-digest@quora.com>")), 0)

        # Alison Courses HTML with table[class=full] and DTD link
        alison_html = """<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN" "http://www.w3.org/TR/html4/loose.dtd">
        <html><head><style>table[class=full]{width:100%!important;}</style></head>
        <body><p>Get 25% off on all Digital Certificates and Diplomas!</p>
        <a href="https://alison.com/unsubscribe">Manage your email preferences</a></body></html>"""
        self.assertEqual(len(extract_meetings(alison_html, self.prefs, source="email", sender="Alison Courses <noreply@us-skills.alison.com>")), 0)

        # Indeed Job Alert
        indeed = "Indeed Job Alert 16 new remote developer jobs in Nigeria. To unsubscribe from this job alert, click here."
        self.assertEqual(len(extract_meetings(indeed, self.prefs, source="email", sender='"Indeed" <donotreply@jobalert.indeed.com>')), 0)

        # Selar Blog marketing email
        selar = "Hello Jibril,\nSocial media has a way of showing us the glamorous highlights... This week on the blog: Read it here.\nFirst Draft with Selar."
        self.assertEqual(len(extract_meetings(selar, self.prefs, source="email", sender="Jenny from Selar <no-reply@selar.co>")), 0)

    def test_extract_meetings_clean_html_with_real_meeting(self):
        html_msg = """<html><body><p>Hi team,</p><p>We have a <b>Project Sync</b> tomorrow at 3pm.</p>
        <p>Join Zoom: <a href="https://zoom.us/j/123456789">https://zoom.us/j/123456789</a></p></body></html>"""
        meetings = extract_meetings(html_msg, self.prefs, source="email", sender="Alex Mercer")
        self.assertEqual(len(meetings), 1)
        self.assertEqual(meetings[0].starts_at.hour, 15)
        self.assertEqual(meetings[0].location, "https://zoom.us/j/123456789")


if __name__ == '__main__':
    unittest.main()


