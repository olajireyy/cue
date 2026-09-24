"""
scheduler.py - The background engine that makes Cue run continuously.

This is the "always watching" part of Cue. It runs in a loop and does
two things on repeat:

    Every 30 seconds:  Check if any alarms need to fire
    Every 5 minutes:   Scan email for new messages

HOW IT WORKS:
    1. Start the loop
    2. Each tick (every 30 seconds):
       a. Query the database for alarms where remind_at <= now AND triggered = 0
       b. For each due alarm, fire a notification + sound
       c. Mark the alarm as triggered so it doesn't fire again
    3. Every Nth tick (configurable):
       a. Run the email scanner
       b. Any new meetings go into the database
    4. Repeat forever until you stop it (Ctrl+C)

WHY 30 SECONDS?
    - Too fast (1 second): wastes CPU for no reason
    - Too slow (5 minutes): you might get the notification AFTER the meeting started
    - 30 seconds: worst case, your notification is 30 seconds late. Good enough.
"""

import time
from datetime import datetime, timedelta

from cue.extractor.preferences import UserPreferences
from cue.storage.database import (
    get_due_alarms,
    mark_alarm_triggered,
    get_pending_meetings,
    save_meeting,
    save_message,
    save_alarm,
    mark_message_processed,
    update_meeting_status,
)
from cue.extractor import extract_meetings, should_scan
from cue.alarms.notifier import send_meeting_alert


def check_alarms():
    """
    Check for alarms that should fire right now.

    Queries the database for alarms where:
    - remind_at <= current time (it's time to remind)
    - triggered = 0 (hasn't been fired yet)

    For each due alarm, sends a notification and marks it as triggered.
    """
    due_alarms = get_due_alarms()

    if not due_alarms:
        return 0

    fired = 0
    for alarm in due_alarms:
        meeting_time = datetime.fromisoformat(alarm['starts_at'])
        now = datetime.now()

        # Calculate how many minutes until the meeting
        minutes_until = max(0, int((meeting_time - now).total_seconds() / 60))

        # Fire the notification
        send_meeting_alert(
            title=alarm['title'],
            time_str=meeting_time.strftime('%I:%M %p'),
            location=alarm.get('location'),
            minutes_before=minutes_until,
        )

        # Mark as triggered so it doesn't fire again
        mark_alarm_triggered(alarm['id'])
        fired += 1

    return fired


def scan_and_process(prefs: UserPreferences):
    """
    Scan email accounts and process new messages strictly from connection time onwards.
    Supports both database-configured accounts and email_accounts.json.
    """
    import json
    from cue.storage.database import get_connection

    accounts = []
    # 1. Try reading active email accounts from SQLite database
    try:
        conn = get_connection()
        rows = conn.execute("SELECT name, host, port, email, password, user_id, created_at FROM dashboard_emailaccount WHERE is_active = 1").fetchall()
        conn.close()
        for r in rows:
            accounts.append(dict(r))
    except Exception:
        pass

    # 2. Fall back to email_accounts.json if DB has none
    if not accounts:
        try:
            with open('email_accounts.json', 'r') as f:
                data = json.load(f)
            accounts = data.get("email_accounts", [])
        except FileNotFoundError:
            return 0

    if not accounts or (len(accounts) == 1 and accounts[0].get('email', '').startswith('YOUR_')):
        return 0

    from cue.watchers.email_watcher import fetch_unseen_emails

    total = 0
    for account in accounts:
        try:
            # Determine since_datetime cutoff from account creation timestamp
            since_dt = None
            if account.get("created_at"):
                try:
                    since_dt = datetime.fromisoformat(str(account["created_at"]))
                except Exception:
                    since_dt = None

            raw_emails = fetch_unseen_emails(
                host=account["host"],
                email_address=account["email"],
                password=account["password"],
                port=account.get("port", 993),
                since_datetime=since_dt,
            )

            name = account.get("name", account["email"])
            acc_user_id = account.get("user_id")

            for raw in raw_emails:
                full_text = f"{raw.subject}\n{raw.body}"
                meetings = extract_meetings(full_text, prefs, source=f"email:{name}")
                has_keywords = should_scan(full_text, prefs)

                # Strict Gate: Only save to history if meetings or keywords are detected
                if not meetings and not has_keywords:
                    continue

                message_id = save_message(
                    source=f"email:{name}",
                    sender=raw.sender,
                    subject=raw.subject,
                    body=raw.body,
                    received_at=raw.received_at,
                    user_id=acc_user_id,
                )

                for meeting in meetings:
                    meeting_id = save_meeting(meeting, source_message_id=message_id, user_id=acc_user_id)
                    total += 1

                    if prefs.auto_alarm:
                        remind_at = meeting.starts_at - timedelta(
                            minutes=prefs.reminder_minutes_before
                        )
                        save_alarm(meeting_id, remind_at)

                mark_message_processed(message_id)

        except Exception as e:
            print(f"[SCAN] Error scanning {account.get('name', '?')}: {e}")

    return total


def run_scheduler(prefs: UserPreferences,
                  alarm_interval: int = 30,
                  scan_interval: int = 300):
    """
    The main loop — runs forever, checking alarms and scanning email.

    Args:
        prefs: User preferences (keywords, alarm settings)
        alarm_interval: Seconds between alarm checks (default: 30)
        scan_interval: Seconds between email scans (default: 300 = 5 minutes)

    Stop with Ctrl+C.
    """
    print("=" * 50)
    print("CUE IS RUNNING")
    print("=" * 50)
    print(f"  Alarm check:  every {alarm_interval} seconds")
    print(f"  Email scan:   every {scan_interval // 60} minutes")
    print(f"  Auto alarm:   {'ON' if prefs.auto_alarm else 'OFF'}")
    print(f"  Reminder:     {prefs.reminder_minutes_before} min before meeting")
    print()
    print("Press Ctrl+C to stop")
    print("=" * 50)

    # Track when we last scanned email
    last_scan = 0  # 0 means "scan immediately on first run"

    try:
        while True:
            now = time.time()

            # --- Check alarms every tick ---
            fired = check_alarms()
            if fired:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Fired {fired} alarm(s)")

            # --- Scan email periodically ---
            if now - last_scan >= scan_interval:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Scanning email...")
                found = scan_and_process(prefs)
                if found:
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] Found {found} new meeting(s)")
                last_scan = now

            # --- Show a heartbeat every 5 minutes so you know it's alive ---
            # (only if nothing else printed this tick)
            if not fired:
                # Print a subtle dot every 5 minutes
                pass

            # Sleep until next check
            time.sleep(alarm_interval)

    except KeyboardInterrupt:
        print("\n[CUE] Stopped. Your meetings are still saved in the database.")
        print("[CUE] Run 'python main.py inbox' to see pending meetings.")
