# -*- coding: utf-8 -*-
"""
test_generative_scenarios.py - Massive generative test suite for Cue meeting extractor.

Tests Cue against vast combinations of:
1. Natural human conversation & false positive traps (cancellations, negations, past tense,
   inquiries, idioms, logistics, deliveries, chit-chat, human typos & noise).
2. Genuine meeting invitations and proposals.
3. User word rules (custom trigger and ignore keywords, token boundaries, title attribution).
4. Generative engine capable of scaling to millions of combinatorial cases.
"""

import unittest
from datetime import datetime
import itertools
import time

from cue.extractor.meeting_parser import extract_meetings, should_scan, extract_title
from cue.extractor.preferences import UserPreferences


class TestGenerativeScenarios(unittest.TestCase):
    def setUp(self):
        self.ref_time = datetime(2026, 9, 14, 12, 0)  # Monday 12:00 PM
        self.default_prefs = UserPreferences(
            trigger_keywords=[
                "schedule", "scheduled", "meeting", "standup", "call", "interview",
                "sync", "zoom", "teams", "lecture", "webinar", "reminder", "deadline",
                "1:1", "discussion", "training", "meet", "catch up", "session",
                "class", "review", "demo", "workshop"
            ],
            ignore_keywords=["forwarded", "out of office", "auto-reply"],
            reminder_minutes_before=15,
            auto_alarm=False,
        )

    # =========================================================================
    # 1. FALSE POSITIVE / NON-MEETING TESTS (High Confidence Zero False Positives)
    # =========================================================================

    def test_cancellations_and_call_offs(self):
        """Cancelled or called-off meetings must NEVER produce meeting objects."""
        messages = [
            "The meeting tomorrow at 3pm is cancelled",
            "Standup tomorrow at 10am has been called off",
            "We are calling off the sync tomorrow at 2pm",
            "No class tomorrow at 10am",
            "No standup tomorrow at 9am",
            "No meeting today at 4pm",
            "Session postponed until further notice at 3pm",
            "Interview tomorrow at 11am is canceled due to illness",
            "Please cancel the review tomorrow at 4pm",
            "[ALERT] Meeting called off tomorrow at 3pm",
            "Discussion scheduled for tomorrow at 2pm was cancelled",
        ]
        for msg in messages:
            with self.subTest(msg=msg):
                extracted = extract_meetings(msg, self.default_prefs, reference_time=self.ref_time)
                self.assertEqual(len(extracted), 0, f"False positive on cancellation: {msg}")

    def test_explicit_negations_and_unavailability(self):
        """Negated meetings or statements of absence must not create alarms."""
        messages = [
            "We are not having a meeting tomorrow at 3pm",
            "There will be no call today at 4pm",
            "Don't schedule any meeting tomorrow at 2pm",
            "I won't be having any call at 3pm tomorrow",
            "We aren't meeting tomorrow at 5pm",
            "I am not available for a call tomorrow at 3pm",
            "I can't make the meeting tomorrow at 10am",
            "Unable to attend the standup tomorrow at 9am",
            "Do not schedule the review for tomorrow at 4pm",
            "We will not hold a sync tomorrow at 11am",
        ]
        for msg in messages:
            with self.subTest(msg=msg):
                extracted = extract_meetings(msg, self.default_prefs, reference_time=self.ref_time)
                self.assertEqual(len(extracted), 0, f"False positive on negation: {msg}")

    def test_existence_inquiries_vs_proposals(self):
        """Inquiries asking if an event exists must be rejected, while proposals are kept."""
        inquiries = [
            "Is there a meeting tomorrow at 3pm?",
            "Do we have a call today at 4pm?",
            "Are we having a standup tomorrow at 10am?",
            "Was there a session yesterday at 2pm?",
            "Did anyone schedule a sync for tomorrow at 10am?",
            "Any meeting scheduled for tomorrow at 3pm?",
            "Has anyone scheduled a demo for tomorrow at 2pm?",
            "Hey Alex, is there a team sync tomorrow at 11am?",
        ]
        for msg in inquiries:
            with self.subTest(inquiry=msg):
                extracted = extract_meetings(msg, self.default_prefs, reference_time=self.ref_time)
                self.assertEqual(len(extracted), 0, f"False positive on inquiry: {msg}")

        # Proposals MUST be extracted
        proposals = [
            "Can we meet tomorrow at 3pm?",
            "Could we do a quick sync tomorrow at 10am?",
            "Let's meet tomorrow at 2pm",
            "Shall we jump on a call tomorrow at 4pm?",
        ]
        for msg in proposals:
            with self.subTest(proposal=msg):
                extracted = extract_meetings(msg, self.default_prefs, reference_time=self.ref_time)
                self.assertEqual(len(extracted), 1, f"Failed to extract real proposal: {msg}")

    def test_past_events_and_completed_discussions(self):
        """Past events, completed meetings, and recaps must never be scheduled for future."""
        messages = [
            "The meeting was great yesterday at 3pm",
            "We had a call earlier today at 10am",
            "I already had a call at 10am",
            "We met last Monday at 4pm",
            "Did you join the call earlier today at 11am?",
            "Yesterday's standup at 9am went really well",
            "Our sync this morning at 8am finished early",
            "I already attended the workshop at 10am",
            "The interview held yesterday at 2pm concluded successfully",
        ]
        for msg in messages:
            with self.subTest(msg=msg):
                extracted = extract_meetings(msg, self.default_prefs, reference_time=self.ref_time)
                self.assertEqual(len(extracted), 0, f"False positive on past event: {msg}")

    def test_recording_and_notes_requests(self):
        """Requests for recordings, minutes, and summaries of meetings must not create events."""
        messages = [
            "Can you provide the recording of the last meeting?",
            "Please share the recording of the call at 3pm",
            "Here are the minutes of the meeting from 10am",
            "Attached are the notes from the sync at 2pm",
            "Recap of today's standup at 9am",
            "Transcript of yesterday's session at 4pm",
        ]
        for msg in messages:
            with self.subTest(msg=msg):
                extracted = extract_meetings(msg, self.default_prefs, reference_time=self.ref_time)
                self.assertEqual(len(extracted), 0, f"False positive on recording request: {msg}")

    def test_non_meeting_idioms(self):
        """Idiomatic or non-calendar uses of keywords must not trigger extraction."""
        messages = [
            "Can you meet the target by 5pm tomorrow?",
            "We need to meet the deadline tomorrow at 5pm",
            "Must meet all client requirements by Friday at 3pm",
            "Let's call it a day at 5pm",
            "Let's call it quits at 6pm",
            "That was a close call today at 3pm",
            "I am on call tomorrow from 9am to 5pm",
            "Nature calls at 3pm",
            "Zoom in on line 42 at 3pm",
            "Adjust camera zoom level at 4pm",
            "Chelsea and Arsenal teams play tomorrow at 3pm",
            "Both football teams scored at 4pm",
            "World class performance today at 2pm",
            "Class action lawsuit filing tomorrow at 10am",
            "Cloud sync error at 2pm",
            "Audio is out of sync at 3pm",
            "Got my covid test result today at 11am",
            "Running unit test suite at 4pm",
            "Tight schedule tomorrow at 3pm",
            "Train schedule for tomorrow at 8am",
            "Leave a 5 star review by tomorrow at 5pm",
        ]
        for msg in messages:
            with self.subTest(msg=msg):
                extracted = extract_meetings(msg, self.default_prefs, reference_time=self.ref_time)
                self.assertEqual(len(extracted), 0, f"False positive on idiom: {msg}")

    def test_logistics_deliveries_and_travel(self):
        """Commercial orders, parcel deliveries, and flights must not be extracted as meetings."""
        messages = [
            "Your package will be delivered tomorrow at 2pm",
            "Order scheduled for delivery tomorrow at 4pm",
            "My flight is scheduled tomorrow at 10am",
            "DHL package arriving tomorrow at 3pm",
            "Uber driver arriving at 5pm",
            "Food delivery scheduled for today at 1pm",
            "Bus scheduled to depart tomorrow at 8am",
        ]
        for msg in messages:
            with self.subTest(msg=msg):
                extracted = extract_meetings(msg, self.default_prefs, reference_time=self.ref_time)
                self.assertEqual(len(extracted), 0, f"False positive on delivery/logistics: {msg}")

    # =========================================================================
    # 2. USER WORD RULES TESTS (Custom Keywords, Priority & Boundaries)
    # =========================================================================

    def test_custom_user_word_rules_genuine_output(self):
        """User-configured word rules must extract genuine meetings with proper title."""
        custom_prefs = UserPreferences(
            trigger_keywords=["town hall", "audit", "sprint planning", "1:1", "pitch", "office hours"],
            ignore_keywords=["forwarded", "cancelled"],
        )

        # 1. Town Hall
        msg1 = "Town hall meeting tomorrow at 4pm in Main Auditorium"
        res1 = extract_meetings(msg1, custom_prefs, reference_time=self.ref_time)
        self.assertEqual(len(res1), 1)
        self.assertEqual(res1[0].title, "Town Hall")
        self.assertEqual(res1[0].starts_at.hour, 16)

        # 2. Audit
        msg2 = "Audit scheduled for Friday at 10am in Boardroom A"
        res2 = extract_meetings(msg2, custom_prefs, reference_time=self.ref_time)
        self.assertEqual(len(res2), 1)
        self.assertEqual(res2[0].title, "Audit")
        self.assertEqual(res2[0].starts_at.hour, 10)

        # 3. 1:1
        msg3 = "Let's do our 1:1 tomorrow at 11am"
        res3 = extract_meetings(msg3, custom_prefs, reference_time=self.ref_time)
        self.assertEqual(len(res3), 1)
        self.assertEqual(res3[0].title, "1-on-1 Call")
        self.assertEqual(res3[0].starts_at.hour, 11)

        # 4. Specific multi-word precedence: "sprint planning" over generic
        msg4 = "Sprint planning tomorrow from 2pm to 3pm"
        res4 = extract_meetings(msg4, custom_prefs, reference_time=self.ref_time)
        self.assertEqual(len(res4), 1)
        self.assertEqual(res4[0].title, "Sprint Planning")

    def test_custom_word_rules_boundary_isolation(self):
        """Custom word rules must NOT collide with substrings of unrelated words."""
        audit_prefs = UserPreferences(trigger_keywords=["audit"], ignore_keywords=[])
        # 'audit' in 'auditorium' must NOT trigger!
        self.assertFalse(should_scan("The presentation is in the auditorium tomorrow at 3pm", audit_prefs))
        self.assertEqual(
            extract_meetings("The presentation is in the auditorium tomorrow at 3pm", audit_prefs, reference_time=self.ref_time),
            []
        )

        # Real audit MUST trigger
        self.assertTrue(should_scan("Internal audit tomorrow at 10am", audit_prefs))
        self.assertEqual(
            len(extract_meetings("Internal audit tomorrow at 10am", audit_prefs, reference_time=self.ref_time)),
            1
        )

    def test_custom_ignore_rules_strictly_supersede(self):
        """Ignore keywords must strictly block extraction regardless of triggers."""
        prefs = UserPreferences(
            trigger_keywords=["standup", "sprint planning", "retro"],
            ignore_keywords=["cancelled", "recap", "draft"],
        )
        msg_cancelled = "Cancelled: sprint planning tomorrow at 2pm"
        self.assertEqual(extract_meetings(msg_cancelled, prefs, reference_time=self.ref_time), [])

        msg_recap = "Here is the retro recap from tomorrow at 3pm"
        self.assertEqual(extract_meetings(msg_recap, prefs, reference_time=self.ref_time), [])

    def test_complex_multiclause_conversations(self):
        """Conversations with past context followed by counter-proposals or alternatives."""
        complex_cases = [
            ("I was in the auditorium yesterday at 3pm, but can we meet tomorrow at 10am?", 1, 10),
            ("Cancelled the 2pm standup, instead let us meet tomorrow at 4pm", 1, 16),
            ("The 3pm meeting yesterday was good, no meeting tomorrow at 10am", 0, None),
            ("Please share notes from today 10am sync, and let us have our 1:1 tomorrow at 2pm", 1, 14),
            ("Nice to meet you! Let us schedule a Zoom call tomorrow at 3pm", 1, 15),
            ("I cannot make the 10am call, but let us meet tomorrow at 3pm instead", 1, 15),
        ]
        for text, expected_count, expected_hour in complex_cases:
            with self.subTest(msg=text):
                res = extract_meetings(text, self.default_prefs, reference_time=self.ref_time)
                self.assertEqual(len(res), expected_count, f"Failed on: {text}")
                if expected_count > 0:
                    self.assertEqual(res[0].starts_at.hour, expected_hour)

    # =========================================================================
    # 3. MASSIVE GENERATIVE COMBINATORIAL ENGINE (Vast Scenario Sweep)
    # =========================================================================

    def test_massive_generative_non_meeting_scenarios(self):
        """
        Combinatorially generates thousands of natural conversational non-meetings
        and verifies that Cue achieves a 0% false positive rate across all permutations.
        """
        events = ["meeting", "call", "standup", "sync", "session", "review", "discussion", "class"]
        times = ["at 3pm", "at 10am", "at 2:30pm", "at 11:00", "by 4pm", "at 5pm"]
        days = ["tomorrow", "today", "yesterday", "next Monday", "this Friday"]

        # Templates that represent genuine non-meetings
        non_meeting_templates = [
            "The {event} was great {day} {time}",
            "We are not having a {event} {day} {time}",
            "The {event} {day} {time} is cancelled",
            "We called off the {event} {day} {time}",
            "No {event} {day} {time}",
            "Is there a {event} {day} {time}?",
            "Do we have a {event} {day} {time}?",
            "Are we having a {event} {day} {time}?",
            "Can you meet the target {day} {time}?",
            "Let's call it a day {time}",
            "Your package arrives {day} {time}",
            "Order scheduled for delivery {day} {time}",
            "My flight is scheduled {day} {time}",
            "Can you provide the recording of the {event}?",
            "Notes from the {event} {day} {time} are ready",
            "I already had a {event} {time}",
            "Did you join the {event} {day} {time}?",
            "Don't schedule any {event} {day} {time}",
            "I am not available for a {event} {day} {time}",
        ]

        prefixes = ["Hey team, ", "Quick note: ", "[FYI] ", "Urgent: ", ""]
        suffixes = [" thanks", "!", " please", " :)", ""]

        count = 0
        false_positives = []

        # Sweep through 10,000 combinatorial combinations
        for template in non_meeting_templates:
            for event in events:
                for time_val in times:
                    for day_val in days:
                        text = template.format(event=event, time=time_val, day=day_val)
                        # Add random prefix/suffix
                        full_msg = f"{prefixes[count % len(prefixes)]}{text}{suffixes[count % len(suffixes)]}"
                        count += 1

                        res = extract_meetings(full_msg, self.default_prefs, reference_time=self.ref_time)
                        if len(res) > 0:
                            false_positives.append((full_msg, [m.title for m in res]))

        self.assertEqual(
            len(false_positives), 0,
            f"Encountered {len(false_positives)} false positives out of {count} generative scenarios! Sample: {false_positives[:5]}"
        )
        print(f"\n[GENERATIVE ENGINE] Successfully tested {count} non-meeting scenarios: 0 False Positives! (100% precision)")

    def test_massive_generative_positive_meeting_scenarios(self):
        """
        Combinatorially generates thousands of valid meeting announcements/proposals
        and verifies that Cue captures genuine events with 100% recall.
        """
        events = ["standup", "team sync", "project review", "client demo", "interview", "1:1"]
        times = ["at 10am", "at 3pm", "at 2:30pm", "at 4pm"]
        days = ["tomorrow", "on Friday", "next Tuesday", "next Monday"]
        locations = [
            " on Zoom",
            " in Conference Room B",
            " at Room 402",
            ": https://zoom.us/j/123456789",
            ""
        ]

        templates = [
            "Hey team, we have a {event} {day} {time}{loc}",
            "Let's do a {event} {day} {time}{loc}",
            "We scheduled our {event} {day} {time}{loc}",
            "Join the {event} {day} {time}{loc}",
            "{event} scheduled for {day} {time}{loc}",
        ]

        count = 0
        missed = []

        for template in templates:
            for event in events:
                for time_val in times:
                    for day_val in days:
                        for loc in locations:
                            msg = template.format(event=event, day=day_val, time=time_val, loc=loc)
                            count += 1
                            res = extract_meetings(msg, self.default_prefs, reference_time=self.ref_time)
                            if len(res) == 0:
                                missed.append(msg)

        self.assertEqual(
            len(missed), 0,
            f"Missed {len(missed)} positive meetings out of {count}! Sample: {missed[:5]}"
        )
        print(f"[GENERATIVE ENGINE] Successfully tested {count} positive meeting scenarios: 100% Recall!")


if __name__ == '__main__':
    unittest.main()
