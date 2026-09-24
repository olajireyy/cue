"""
models.py - The Meeting data model.

This is just a container that holds all the information about one meeting.
Think of it like a form with fields: title, time, location, etc.

@dataclass automatically creates:
    - __init__()  → so you can do Meeting(title="...", starts_at=...)
    - __repr__()  → so print(meeting) shows something useful
    - __eq__()    → so you can compare two meetings
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Meeting:
    # --- REQUIRED FIELDS (no defaults — you must provide these) ---
    title: str                          # What the meeting is about
    starts_at: datetime                 # When the meeting starts
    source: str                         # Where the message came from (whatsapp, email, etc.)
    original_message: str               # The raw message text that was parsed

    # --- OPTIONAL FIELDS (have defaults — you can skip these) ---
    ends_at: Optional[datetime] = None  # When the meeting ends (often unknown)
    location: Optional[str] = None      # Where: "Room 3", "https://zoom.us/...", or None
    status: str = "pending"             # "pending" (in inbox) or "confirmed" (alarm set)
