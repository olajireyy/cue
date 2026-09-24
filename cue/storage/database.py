"""
database.py - SQLite database for storing messages, meetings, and alarms.

WHY SQLITE?
    - It's a file-based database — no server to install or run
    - Built into Python (import sqlite3) — no pip install needed
    - Works offline — the database is just a .db file on your disk
    - Perfect for a local app like Cue
    - Later when you add Django, Django can use this same SQLite file

HOW SQLITE WORKS:
    1. You connect to a .db file (created automatically if it doesn't exist)
    2. You run SQL commands to create tables, insert data, query data
    3. You close the connection when done
    4. The data persists in the file — it survives app restarts

SQL BASICS (the language you use to talk to databases):
    CREATE TABLE  → makes a new table (like creating a spreadsheet)
    INSERT INTO   → adds a new row
    SELECT        → reads data
    UPDATE        → changes existing data
    WHERE         → filters which rows to affect
"""

import sqlite3
from datetime import datetime, timedelta
from typing import Optional

from cue.extractor.models import Meeting


# The database file path — this file gets created automatically
DB_PATH = "cue.db"


def get_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    """
    Open a connection to the SQLite database.

    sqlite3.Row makes rows behave like dictionaries —
    you can access columns by name (row['title']) instead of
    by index (row[0]). Much more readable.
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # Access columns by name
    conn.execute("PRAGMA foreign_keys = ON")  # Enable foreign key constraints
    return conn


def create_tables(db_path: str = DB_PATH):
    """
    Create the database tables if they don't already exist.

    This is safe to call multiple times — 'IF NOT EXISTS' means
    it won't error or overwrite if the tables are already there.

    THREE TABLES:
    1. messages  — raw messages from email/WhatsApp/Telegram
    2. meetings  — extracted meeting info (parsed from messages)
    3. alarms    — reminders linked to meetings
    """
    conn = get_connection(db_path)

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS messages (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            source      TEXT NOT NULL,
            sender      TEXT,
            subject     TEXT,
            body        TEXT NOT NULL,
            received_at TEXT NOT NULL,
            processed   INTEGER DEFAULT 0,
            created_at  TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS meetings (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            title               TEXT NOT NULL,
            starts_at           TEXT NOT NULL,
            ends_at             TEXT,
            location            TEXT,
            source              TEXT NOT NULL,
            original_message    TEXT,
            status              TEXT DEFAULT 'pending',
            source_message_id   INTEGER REFERENCES messages(id),
            created_at          TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS alarms (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            meeting_id  INTEGER REFERENCES meetings(id),
            remind_at   TEXT NOT NULL,
            triggered   INTEGER DEFAULT 0,
            created_at  TEXT DEFAULT CURRENT_TIMESTAMP
        );
    """)

    conn.commit()
    conn.close()
    print("[DB] Tables created successfully")


# ============================================================
# MESSAGE OPERATIONS
# ============================================================

def save_message(source: str, sender: str, subject: str,
                 body: str, received_at: datetime,
                 user_id: Optional[int] = None,
                 db_path: str = DB_PATH) -> int:
    """
    Save a raw message to the database with deduplication against double scans.
    Returns the message ID (new or existing).
    Supports user_id foreign key for multi-user isolation.
    """
    import re
    # Clean invisible unicode direction markers from WhatsApp Web
    clean_body = re.sub(r'[\u202a\u202c\u200e\u200f\ufeff\xa0]', ' ', body).strip()
    clean_sender = re.sub(r'[\u202a\u202c\u200e\u200f\ufeff\xa0]', ' ', sender or '').strip()

    conn = get_connection(db_path)
    cols = [c[1] for c in conn.execute("PRAGMA table_info(messages)").fetchall()]

    # Check for existing message with identical body in last 10 minutes
    cutoff = (received_at - timedelta(minutes=10)).isoformat()
    if 'user_id' in cols and user_id is not None:
        existing = conn.execute(
            """SELECT id, sender, source FROM messages 
               WHERE (body = ? OR REPLACE(REPLACE(body, char(8234), ''), char(8236), '') = ?) 
               AND received_at >= ? AND user_id = ? 
               ORDER BY id DESC LIMIT 1""",
            (clean_body, clean_body, cutoff, user_id)
        ).fetchone()
    else:
        existing = conn.execute(
            """SELECT id, sender, source FROM messages 
               WHERE (body = ? OR REPLACE(REPLACE(body, char(8234), ''), char(8236), '') = ?) 
               AND received_at >= ? 
               ORDER BY id DESC LIMIT 1""",
            (clean_body, clean_body, cutoff)
        ).fetchone()

    if existing:
        msg_id, ex_sender = existing['id'], existing['sender']
        # If new sender is more specific than existing (e.g. "Mariam" vs "Cue group"), update message
        if clean_sender and clean_sender != ex_sender and ("group" in (ex_sender or '').lower() or not ex_sender):
            conn.execute(
                "UPDATE messages SET sender = ?, source = ? WHERE id = ?",
                (clean_sender, source, msg_id)
            )
            conn.commit()
        conn.close()
        return msg_id

    # Insert new message (received_at = actual message sent time, created_at = scan time)
    now_iso = datetime.now().isoformat()
    if 'created_at' in cols:
        if 'user_id' in cols and user_id is not None:
            cursor = conn.execute(
                """INSERT INTO messages (source, sender, subject, body, received_at, user_id, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (source, clean_sender, subject, clean_body, received_at.isoformat(), user_id, now_iso)
            )
        else:
            cursor = conn.execute(
                """INSERT INTO messages (source, sender, subject, body, received_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (source, clean_sender, subject, clean_body, received_at.isoformat(), now_iso)
            )
    else:
        if 'user_id' in cols and user_id is not None:
            cursor = conn.execute(
                """INSERT INTO messages (source, sender, subject, body, received_at, user_id)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (source, clean_sender, subject, clean_body, received_at.isoformat(), user_id)
            )
        else:
            cursor = conn.execute(
                """INSERT INTO messages (source, sender, subject, body, received_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (source, clean_sender, subject, clean_body, received_at.isoformat())
            )
    message_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return message_id


def mark_message_processed(message_id: int, db_path: str = DB_PATH):
    """Mark a message as processed so we don't extract from it again."""
    conn = get_connection(db_path)
    conn.execute(
        "UPDATE messages SET processed = 1 WHERE id = ?",
        (message_id,)
    )
    conn.commit()
    conn.close()


# ============================================================
# MEETING OPERATIONS
# ============================================================

def save_meeting(meeting: Meeting, source_message_id: Optional[int] = None,
                 user_id: Optional[int] = None,
                 db_path: str = DB_PATH) -> int:
    """
    Save an extracted meeting to the database with intelligent deduplication.
    If an existing meeting exists for the same start time and similar keyword,
    it updates the existing meeting with richer author attribution and returns its ID.
    """
    conn = get_connection(db_path)
    cols = [c[1] for c in conn.execute("PRAGMA table_info(meetings)").fetchall()]

    # 1. Exact match on title and starts_at
    if 'user_id' in cols and user_id is not None:
        existing = conn.execute(
            "SELECT id, title, source FROM meetings WHERE title = ? AND starts_at = ? AND user_id = ?",
            (meeting.title, meeting.starts_at.isoformat(), user_id)
        ).fetchone()
    else:
        existing = conn.execute(
            "SELECT id, title, source FROM meetings WHERE title = ? AND starts_at = ?",
            (meeting.title, meeting.starts_at.isoformat())
        ).fetchone()

    if existing:
        meeting_id = existing['id']
        conn.close()
        return meeting_id

    # 2. Fuzzy match: check if another meeting with the same base keyword exists at the same time or same date slot
    # e.g., 'Class (from Cue group)' vs 'Class (from Mariam in Cue group)'
    starts_iso = meeting.starts_at.isoformat()
    starts_date = starts_iso[:10]
    new_kw = meeting.title.split('(')[0].strip().lower()

    if 'user_id' in cols and user_id is not None:
        candidates = conn.execute(
            "SELECT id, title, starts_at, source, source_message_id FROM meetings WHERE starts_at LIKE ? AND user_id = ?",
            (f"{starts_date}%", user_id)
        ).fetchall()
    else:
        candidates = conn.execute(
            "SELECT id, title, starts_at, source, source_message_id FROM meetings WHERE starts_at LIKE ?",
            (f"{starts_date}%",)
        ).fetchall()

    for cand in candidates:
        cand_kw = cand['title'].split('(')[0].strip().lower()
        same_time = (cand['starts_at'] == starts_iso)
        # Check if same time slot or 12h AM/PM discrepancy (e.g. 05:00 vs 17:00) with same keyword/channel
        try:
            cand_hour = int(cand['starts_at'][11:13])
            new_hour = int(starts_iso[11:13])
            is_12h_diff = (abs(cand_hour - new_hour) == 12) and (cand['starts_at'][14:] == starts_iso[14:])
        except Exception:
            is_12h_diff = False

        is_same_slot = same_time or is_12h_diff

        if (cand_kw == new_kw or (cand['source'] and meeting.source and cand['source'].split(':')[0] == meeting.source.split(':')[0])) and is_same_slot:
            meeting_id = cand['id']
            # Upgrade existing candidate if new meeting title is more specific or has PM over AM
            upgrade_title = len(meeting.title) > len(cand['title']) or (" in " in meeting.title and " in " not in cand['title'])
            new_starts = meeting.starts_at.isoformat() if not same_time and new_hour > cand_hour else cand['starts_at']
            new_title = meeting.title if upgrade_title else cand['title']
            new_source = meeting.source if upgrade_title else cand['source']

            conn.execute(
                "UPDATE meetings SET title = ?, starts_at = ?, source = ?, source_message_id = COALESCE(?, source_message_id) WHERE id = ?",
                (new_title, new_starts, new_source, source_message_id, meeting_id)
            )
            conn.commit()
            conn.close()
            return meeting_id

    # 3. Insert fresh meeting
    if 'user_id' in cols and user_id is not None:
        cursor = conn.execute(
            """INSERT INTO meetings 
               (title, starts_at, ends_at, location, source, original_message, status, source_message_id, user_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                meeting.title,
                meeting.starts_at.isoformat(),
                meeting.ends_at.isoformat() if meeting.ends_at else None,
                meeting.location,
                meeting.source,
                meeting.original_message,
                meeting.status,
                source_message_id,
                user_id
            )
        )
    else:
        cursor = conn.execute(
            """INSERT INTO meetings 
               (title, starts_at, ends_at, location, source, original_message, status, source_message_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                meeting.title,
                meeting.starts_at.isoformat(),
                meeting.ends_at.isoformat() if meeting.ends_at else None,
                meeting.location,
                meeting.source,
                meeting.original_message,
                meeting.status,
                source_message_id
            )
        )
    meeting_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return meeting_id



def get_pending_meetings(db_path: str = DB_PATH) -> list[dict]:
    """
    Get all meetings with status 'pending' — these are the ones
    sitting in the Inbox waiting for user review.
    """
    conn = get_connection(db_path)
    rows = conn.execute(
        """SELECT * FROM meetings 
           WHERE status = 'pending' 
           ORDER BY starts_at ASC"""
    ).fetchall()
    conn.close()
    # Convert Row objects to regular dicts
    return [dict(row) for row in rows]


def get_upcoming_meetings(hours_ahead: int = 24,
                          db_path: str = DB_PATH) -> list[dict]:
    """
    Get confirmed meetings happening in the next N hours.
    Used by the alarm engine to know what to remind you about.
    """
    now = datetime.now().isoformat()
    future = (datetime.now() + timedelta(hours=hours_ahead)).isoformat()

    conn = get_connection(db_path)
    rows = conn.execute(
        """SELECT * FROM meetings 
           WHERE status = 'confirmed' 
           AND starts_at BETWEEN ? AND ?
           ORDER BY starts_at ASC""",
        (now, future)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def update_meeting_status(meeting_id: int, status: str,
                          db_path: str = DB_PATH):
    """
    Update a meeting's status. Used when the user reviews the Inbox:
    - 'confirmed' → user approved, set alarm
    - 'dismissed' → user doesn't want this meeting tracked
    """
    conn = get_connection(db_path)
    conn.execute(
        "UPDATE meetings SET status = ? WHERE id = ?",
        (status, meeting_id)
    )
    conn.commit()
    conn.close()


def get_all_meetings(db_path: str = DB_PATH) -> list[dict]:
    """Get ALL meetings, regardless of status. Useful for the dashboard."""
    conn = get_connection(db_path)
    rows = conn.execute(
        "SELECT * FROM meetings ORDER BY starts_at ASC"
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ============================================================
# ALARM OPERATIONS
# ============================================================

def save_alarm(meeting_id: int, remind_at: datetime,
               db_path: str = DB_PATH) -> int:
    """Create an alarm for a meeting. Returns the alarm ID."""
    conn = get_connection(db_path)
    cursor = conn.execute(
        "INSERT INTO alarms (meeting_id, remind_at) VALUES (?, ?)",
        (meeting_id, remind_at.isoformat())
    )
    alarm_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return alarm_id


def get_due_alarms(db_path: str = DB_PATH, stale_threshold_mins: int = 15) -> list[dict]:
    """
    Get alarms that should fire NOW — where remind_at has passed
    and the alarm hasn't been triggered yet.
    Automatically marks stale alarms from old/past meetings as triggered
    so they don't blast retroactively when starting the app.
    """
    now = datetime.now()
    now_iso = now.isoformat()
    conn = get_connection(db_path)
    rows = conn.execute(
        """SELECT alarms.*, meetings.title, meetings.starts_at, meetings.location
           FROM alarms 
           JOIN meetings ON alarms.meeting_id = meetings.id
           WHERE alarms.remind_at <= ? AND alarms.triggered = 0""",
        (now_iso,)
    ).fetchall()

    valid_alarms = []
    stale_ids = []

    for r in rows:
        m_dict = dict(r)
        try:
            m_start = datetime.fromisoformat(m_dict['starts_at'])
            # If the meeting already ended/passed more than stale_threshold_mins ago, silence it
            if m_start < (now - timedelta(minutes=stale_threshold_mins)):
                stale_ids.append(m_dict['id'])
            else:
                valid_alarms.append(m_dict)
        except Exception:
            valid_alarms.append(m_dict)

    if stale_ids:
        placeholders = ','.join('?' for _ in stale_ids)
        conn.execute(f"UPDATE alarms SET triggered = 1 WHERE id IN ({placeholders})", stale_ids)
        conn.commit()

    conn.close()
    return valid_alarms


def mark_alarm_triggered(alarm_id: int, db_path: str = DB_PATH):
    """Mark an alarm as triggered so it doesn't fire again."""
    conn = get_connection(db_path)
    conn.execute(
        "UPDATE alarms SET triggered = 1 WHERE id = ?",
        (alarm_id,)
    )
    conn.commit()
    conn.close()

