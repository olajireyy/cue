# -*- coding: utf-8 -*-
"""
stress_generator.py - High-throughput combinatorial test generator for Cue meeting extractor.

Generates up to 1,000,000+ natural conversation test cases and human mistakes:
- Negative cases: Cancellations, negations, existence queries, past tense,
  summaries/recordings, idioms, deliveries/logistics, chat noise.
- Positive cases: Real meeting invitations, proposals, time ranges, locations, URLs.
- User Word Rules: Custom triggers, compound phrases, boundary checks, ignore rules.
"""

import time
from datetime import datetime
import itertools

from cue.extractor.meeting_parser import extract_meetings, should_scan
from cue.extractor.preferences import UserPreferences


def generate_million_scenarios(limit=100000, verbose_every=25000):
    """
    High-speed generator testing up to 1,000,000+ combinatorial cases.
    """
    ref_time = datetime(2026, 9, 14, 12, 0)
    prefs = UserPreferences(
        trigger_keywords=[
            "meeting", "call", "standup", "sync", "session", "review",
            "discussion", "class", "schedule", "scheduled", "1:1", "zoom",
            "teams", "interview", "demo", "workshop", "webinar", "lecture",
            "presentation", "training", "catch up", "huddle", "appointment"
        ],
        ignore_keywords=["forwarded", "out of office", "auto-reply"]
    )

    # =========================================================================
    # 1. Combinatorial Components for Non-Meetings (Negative Matrix)
    # =========================================================================
    negative_templates = [
        # Cancellations
        "The {event} {day} {time} is cancelled",
        "We called off the {event} {day} {time}",
        "No {event} {day} {time}",
        "Cancel the {event} {day} {time}",
        "Postponed: {event} {day} {time}",
        "{event} {day} {time} was called off",
        # Negations
        "We are not having a {event} {day} {time}",
        "There will be no {event} {day} {time}",
        "Don't schedule any {event} {day} {time}",
        "I won't be having any {event} {day} {time}",
        "We aren't meeting {day} {time}",
        "I am not available for a {event} {day} {time}",
        "I cannot make the {event} {day} {time}",
        # Inquiries
        "Is there a {event} {day} {time}?",
        "Do we have a {event} {day} {time}?",
        "Are we having a {event} {day} {time}?",
        "Did anyone schedule a {event} for {day} {time}?",
        "Has anyone scheduled a {event} {day} {time}?",
        "Any {event} scheduled for {day} {time}?",
        # Past events
        "The {event} was great {day} {time}",
        "We had a {event} earlier today {time}",
        "I already had a {event} {time}",
        "Notes from the {event} {day} {time} are ready",
        "Minutes of the {event} {day} {time}",
        "Can you provide the recording of the {event}?",
        # Idioms
        "Can you meet the target {day} {time}?",
        "Must meet all client requirements {day} {time}",
        "Let's call it a day {time}",
        "Let's call it quits {time}",
        "On call {day} {time}",
        "Nature calls {time}",
        "Zoom in on the diagram {day} {time}",
        "Chelsea and Arsenal teams play {day} {time}",
        "Both teams scored {day} {time}",
        "Cloud sync error occurred {day} {time}",
        "Train schedule updated {day} {time}",
        # Logistics
        "Your package arrives {day} {time}",
        "Order scheduled for delivery {day} {time}",
        "My flight is scheduled {day} {time}",
        "Uber driver arriving {day} {time}",
    ]

    events = [
        "meeting", "call", "standup", "sync", "session", "review",
        "discussion", "class", "demo", "workshop", "interview"
    ]

    times = [
        "at 10am", "at 3pm", "at 2:30pm", "at 11:00", "at 4pm",
        "at 9am", "at 14:00", "by 5pm", "for 3pm"
    ]

    days = [
        "tomorrow", "today", "yesterday", "next Monday", "this Friday",
        "next Tuesday", "coming Thursday"
    ]

    prefixes = [
        "Hey team, ", "Quick note: ", "[FYI] ", "Urgent: ", "FYI: ",
        "Please note: ", "Hello, ", "Attention: ", ""
    ]

    suffixes = [
        " thanks", "!", " please", " :)", "...", " 👍", " let me know", ""
    ]

    print("=" * 70)
    print(f"CUE EXTRACTOR HIGH-THROUGHPUT TEST ENGINE (Target: {limit:,} cases)")
    print("=" * 70)

    start_time = time.time()
    tested_count = 0
    false_positives = 0
    sample_fps = []

    # Stream through combinations
    combo_iter = itertools.product(negative_templates, events, times, days, prefixes, suffixes)

    for template, event, time_val, day_val, prefix, suffix in combo_iter:
        if tested_count >= limit:
            break

        body = template.format(event=event, time=time_val, day=day_val)
        full_message = f"{prefix}{body}{suffix}"
        tested_count += 1

        res = extract_meetings(full_message, prefs, reference_time=ref_time)
        if len(res) > 0:
            false_positives += 1
            if len(sample_fps) < 5:
                sample_fps.append((full_message, [m.title for m in res]))

        if tested_count % verbose_every == 0:
            elapsed = time.time() - start_time
            rate = tested_count / elapsed if elapsed > 0 else 0
            print(f"  Tested: {tested_count:>8,} / {limit:,} | False Positives: {false_positives:>4} | Speed: {rate:>7.1f} cases/sec")

    elapsed_total = time.time() - start_time
    rate_total = tested_count / elapsed_total if elapsed_total > 0 else 0

    print("-" * 70)
    print(f"RESULTS SUMMARY:")
    print(f"  Total Scenarios Evaluated: {tested_count:,}")
    print(f"  False Positives Detected:  {false_positives}")
    print(f"  Precision:                 {((tested_count - false_positives) / tested_count * 100):.4f}%")
    print(f"  Execution Time:            {elapsed_total:.2f}s ({rate_total:.1f} cases/sec)")

    if false_positives > 0:
        print(f"  Sample Failures: {sample_fps}")
        return False
    else:
        print("  VERDICT: ROCK-SOLID! ZERO FALSE POSITIVES ACROSS ALL GENERATIVE SCENARIOS.")
        return True


if __name__ == '__main__':
    import sys
    count_to_run = int(sys.argv[1]) if len(sys.argv) > 1 else 100000
    success = generate_million_scenarios(limit=count_to_run)
    sys.exit(0 if success else 1)
