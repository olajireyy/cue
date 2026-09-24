"""
main.py - Cue main script (Phase 2)

Now does TWO things:
1. Scans your email accounts for new messages
2. Runs messages through the extractor and saves meetings to the database

Run with: python main.py

The pipeline:
    Email Inbox → Fetch unread emails → Extractor → Database
"""

import json
import sys
from datetime import datetime, timedelta

from cue.extractor import extract_meetings, should_scan
from cue.extractor.preferences import UserPreferences
from cue.storage.database import (
    create_tables,
    save_message,
    save_meeting,
    save_alarm,
    mark_message_processed,
    get_pending_meetings,
    get_all_meetings,
    update_meeting_status,
)
from cue.watchers.email_watcher import fetch_unseen_emails


def load_email_accounts(filepath: str = "email_accounts.json") -> list[dict]:
    """Load email account configs from the JSON file."""
    try:
        with open(filepath, 'r') as f:
            data = json.load(f)
        return data.get("email_accounts", [])
    except FileNotFoundError:
        print(f"[ERROR] {filepath} not found!")
        print("  Create it with your email settings. See email_accounts.json")
        return []


def scan_emails(prefs: UserPreferences):
    """
    The main pipeline: fetch emails → extract meetings → save to database.
    
    This is the core loop that makes Cue work:
    1. Load email account settings
    2. For each account, fetch unread emails via IMAP
    3. For each email, save the raw message to the database
    4. Run the message through the extractor
    5. If a meeting is found, save it to the database
    6. If auto_alarm is on, create an alarm too
    """
    accounts = load_email_accounts()

    if not accounts:
        print("[SCAN] No email accounts configured")
        return

    total_meetings = 0

    for account in accounts:
        name = account.get("name", account["email"])
        print(f"\n{'='*50}")
        print(f"Scanning: {name}")
        print('='*50)

        # Fetch unread emails from this account (from last 24h by default if no date specified)
        raw_emails = fetch_unseen_emails(
            host=account["host"],
            email_address=account["email"],
            password=account["password"],
            port=account.get("port", 993),
            since_datetime=datetime.now() - timedelta(hours=24),
        )

        for raw in raw_emails:
            full_text = f"{raw.subject}\n{raw.body}"

            # Step 1: Run through the extractor
            meetings = extract_meetings(
                message=full_text,
                prefs=prefs,
                source=f"email:{name}",
            )
            has_keywords = should_scan(full_text, prefs)

            # Strict Gate: Only save to history if meetings or keywords are detected
            if not meetings and not has_keywords:
                continue

            # Step 2: Save the raw message to the database
            message_id = save_message(
                source=f"email:{name}",
                sender=raw.sender,
                subject=raw.subject,
                body=raw.body,
                received_at=raw.received_at,
            )

            # Step 3: Save any meetings found
            for meeting in meetings:
                meeting_id = save_meeting(meeting, source_message_id=message_id)
                total_meetings += 1
                print(f"\n[+] MEETING FOUND:")
                print(f"    Title:    {meeting.title}")
                print(f"    Time:     {meeting.starts_at.strftime('%A, %B %d %Y at %I:%M %p')}")
                print(f"    Location: {meeting.location or 'Not specified'}")
                print(f"    Status:   {meeting.status}")

                # Step 4: If auto_alarm is on, create an alarm
                if prefs.auto_alarm:
                    remind_at = meeting.starts_at - timedelta(
                        minutes=prefs.reminder_minutes_before
                    )
                    save_alarm(meeting_id, remind_at)
                    print(f"    Alarm:    {prefs.reminder_minutes_before} min before")

            # Mark the raw message as processed
            mark_message_processed(message_id)

    print(f"\n{'='*50}")
    print(f"Scan complete: {total_meetings} meeting(s) found")
    print('='*50)


def show_inbox():
    """Show all pending meetings (the Inbox view)."""
    meetings = get_pending_meetings()

    if not meetings:
        print("\n[INBOX] No pending meetings. Inbox is empty.")
        return

    print(f"\n{'='*50}")
    print("CUE INBOX - Pending Meetings")
    print('='*50)

    for m in meetings:
        starts = datetime.fromisoformat(m['starts_at'])
        print(f"\n  [{m['id']}] {m['title']}")
        print(f"      Time:     {starts.strftime('%A, %B %d at %I:%M %p')}")
        print(f"      Location: {m['location'] or 'Not specified'}")
        print(f"      Source:   {m['source']}")
        print(f"      Status:   {m['status']}")


def show_all_meetings():
    """Show all meetings regardless of status."""
    meetings = get_all_meetings()

    if not meetings:
        print("\n[MEETINGS] No meetings found.")
        return

    print(f"\n{'='*50}")
    print("ALL MEETINGS")
    print('='*50)

    for m in meetings:
        starts = datetime.fromisoformat(m['starts_at'])
        status_icon = "[+]" if m['status'] == 'confirmed' else "[ ]" if m['status'] == 'pending' else "[x]"
        print(f"\n  {status_icon} {m['title']}")
        print(f"      Time:   {starts.strftime('%A, %B %d at %I:%M %p')}")
        print(f"      Source:  {m['source']}")
        print(f"      Status:  {m['status']}")


def demo_with_sample_messages(prefs: UserPreferences):
    """
    Run the Phase 1 sample messages but NOW save them to the database.
    Use this to test the database without setting up email yet.
    """
    print(f"\n{'='*50}")
    print("DEMO MODE - Testing with sample messages")
    print('='*50)

    sample_messages = [
        ("whatsapp", "Boss", "Team meeting tomorrow at 3pm in the conference room"),
        ("whatsapp", "HR", "Hey, are you coming to the standup at 9am?"),
        ("email", "recruiter@company.com", "The interview is scheduled for 10:00 AM, August 20th"),
        ("whatsapp", "Team Lead", "Zoom call at 14:00 hrs - https://zoom.us/j/123456"),
        ("email", "manager@bitrowtech.com", "Let's sync up on Monday at 11am"),
        ("whatsapp", "Colleague", "Just checking in, how's the project going?"),
        ("whatsapp", "Group", "Forwarded: meeting at 2pm in the office"),
    ]

    found = 0
    for source, sender, body in sample_messages:
        # Extract meetings and check keywords first
        meetings = extract_meetings(body, prefs, source=source)
        has_keywords = should_scan(body, prefs)

        # Strict Gate: Only save to history if meetings or keywords are detected
        if not meetings and not has_keywords:
            continue

        # Save raw message
        message_id = save_message(
            source=source,
            sender=sender,
            subject="",
            body=body,
            received_at=datetime.now(),
        )

        for meeting in meetings:
            meeting_id = save_meeting(meeting, source_message_id=message_id)
            found += 1
            print(f"\n[+] SAVED: {meeting.title}")
            print(f"    Time: {meeting.starts_at.strftime('%A, %B %d at %I:%M %p')}")

            if prefs.auto_alarm:
                remind_at = meeting.starts_at - timedelta(
                    minutes=prefs.reminder_minutes_before
                )
                save_alarm(meeting_id, remind_at)

        mark_message_processed(message_id)

    print(f"\n[DEMO] Saved {found} meetings to database")


def confirm_meeting(meeting_id: int, prefs: UserPreferences):
    """
    Confirm a pending meeting and set an alarm for it.
    This is what happens when a user reviews the Inbox and says "yes, remind me."
    """
    from cue.storage.database import update_meeting_status, get_all_meetings

    # Find the meeting
    all_meetings = get_all_meetings()
    target = None
    for m in all_meetings:
        if m['id'] == meeting_id:
            target = m
            break

    if not target:
        print(f"[ERROR] Meeting #{meeting_id} not found")
        return

    if target['status'] != 'pending':
        print(f"[INFO] Meeting #{meeting_id} is already '{target['status']}'")
        return

    # Confirm it
    update_meeting_status(meeting_id, 'confirmed')

    # Set an alarm
    meeting_time = datetime.fromisoformat(target['starts_at'])
    remind_at = meeting_time - timedelta(minutes=prefs.reminder_minutes_before)
    save_alarm(meeting_id, remind_at)

    print(f"[OK] Confirmed: {target['title']}")
    print(f"     Alarm set for {prefs.reminder_minutes_before} min before")
    print(f"     ({remind_at.strftime('%A, %B %d at %I:%M %p')})")


def test_notification():
    """Fire a test notification to make sure your system can show them."""
    from cue.alarms.notifier import send_meeting_alert
    print("[TEST] Sending a test notification...")
    send_meeting_alert(
        title="Test Meeting",
        time_str="This is a test notification from Cue",
        location="Your Desktop",
        minutes_before=5,
    )
    print("[TEST] Did you see/hear it? If not, check your Windows notification settings.")


if __name__ == '__main__':
    # Step 1: Create database tables (safe to call multiple times)
    create_tables()

    # Step 2: Load preferences
    prefs = UserPreferences.load_preferences('config.json')

    # Step 3: Check command line arguments
    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == "scan":
            scan_emails(prefs)

        elif command == "inbox":
            show_inbox()

        elif command == "all":
            show_all_meetings()

        elif command == "demo":
            demo_with_sample_messages(prefs)

        elif command == "run":
            # Start the background scheduler (alarm checks + email scanning)
            from cue.alarms.scheduler import run_scheduler
            run_scheduler(prefs)

        elif command == "confirm":
            # Confirm a pending meeting: python main.py confirm 3
            if len(sys.argv) < 3:
                print("Usage: python main.py confirm <meeting_id>")
                print("Run 'python main.py inbox' to see meeting IDs")
            else:
                confirm_meeting(int(sys.argv[2]), prefs)

        elif command == "dismiss":
            # Dismiss a pending meeting: python main.py dismiss 3
            if len(sys.argv) < 3:
                print("Usage: python main.py dismiss <meeting_id>")
            else:
                update_meeting_status(int(sys.argv[2]), 'dismissed')
                print(f"[OK] Meeting #{sys.argv[2]} dismissed")

        elif command == "test-alarm":
            test_notification()

        else:
            print(f"Unknown command: {command}")

    else:
        print("Cue - Never miss a meeting again")
        print()
        print("Commands:")
        print("  python main.py demo         - Test with sample messages")
        print("  python main.py scan         - Scan email accounts for meetings")
        print("  python main.py inbox        - Show pending meetings (Inbox)")
        print("  python main.py all          - Show all meetings")
        print("  python main.py confirm <id> - Confirm a meeting and set alarm")
        print("  python main.py dismiss <id> - Dismiss a meeting")
        print("  python main.py run          - Start Cue (alarm checks + email scan)")
        print("  python main.py test-alarm   - Test notification sound/popup")
        print()
        print("Quick start:")
        print("  1. python main.py demo              (test with sample data)")
        print("  2. python main.py inbox             (see pending meetings)")
        print("  3. python main.py confirm 1         (confirm meeting #1)")
        print("  4. python main.py run               (start alarm engine)")

