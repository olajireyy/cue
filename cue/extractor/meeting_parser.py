# -*- coding: utf-8 -*-
"""
meeting_parser.py - The main brain of Cue.

This module ties everything together:
    1. Check if a message should be scanned (keyword filter + non-meeting intent guards)
    2. Extract date/time from the message
    3. Extract a title (what the meeting is about, prioritizing custom user word rules)
    4. Extract a location (if any)
    5. Return a Meeting object

This is the ONLY file the rest of the app needs to import.
The watchers (email, WhatsApp, Telegram) will all call extract_meetings()
and get back a list of Meeting objects.
"""

import re
from datetime import datetime
from typing import Optional

from cue.extractor.models import Meeting
from cue.extractor.preferences import UserPreferences
from cue.extractor.date_parser import parse_datetime, parse_datetime_range, parse_time, parse_date
from cue.extractor.patterns import (
    URL_PATTERN, MEETING_URL_PATTERN, LOCATION_EXPLICIT, PLATFORM_MENTION,
    PHYSICAL_VENUE, PHYSICAL_ADDRESS, LOCATION_IN, LOCATION_AT, TIME_12H, TIME_24H,
    DAY_NAME, MONTH_DAY, DAY_MONTH, RELATIVE_DAY,
    CANCELLATION_PATTERN, NEGATION_PATTERN, INQUIRY_PATTERN,
    PAST_EVENT_PATTERN, IDIOM_PATTERN, LOGISTICS_PATTERN
)
from cue.extractor.cleaner import clean_html_to_text, is_promotional_or_digest, is_valid_location_url


def _one_edit_apart(left: str, right: str) -> bool:
    """Allow one insertion, deletion, substitution, or adjacent letter swap."""
    if abs(len(left) - len(right)) > 1:
        return False
    if len(left) == len(right):
        if sum(a != b for a, b in zip(left, right)) == 1:
            return True
        return any(left[:i] + left[i + 1] + left[i] + left[i + 2:] == right
                   for i in range(len(left) - 1))
    short, long = sorted((left, right), key=len)
    for index in range(len(long)):
        if long[:index] + long[index + 1:] == short:
            return True
    return False


def _two_edits_apart(left: str, right: str) -> bool:
    """Count small spelling edits, including an adjacent swap, up to two."""
    if abs(len(left) - len(right)) > 2:
        return False
    distances = [[0] * (len(right) + 1) for _ in range(len(left) + 1)]
    for i in range(len(left) + 1):
        distances[i][0] = i
    for j in range(len(right) + 1):
        distances[0][j] = j
    for i in range(1, len(left) + 1):
        for j in range(1, len(right) + 1):
            distances[i][j] = min(
                distances[i - 1][j] + 1,
                distances[i][j - 1] + 1,
                distances[i - 1][j - 1] + (left[i - 1] != right[j - 1]),
            )
            if i > 1 and j > 1 and left[i - 1] == right[j - 2] and left[i - 2] == right[j - 1]:
                distances[i][j] = min(distances[i][j], distances[i - 2][j - 2] + 1)
    return distances[-1][-1] == 2


def _keyword_matches(keyword: str, text: str) -> bool:
    """Match whole rules, common inflections, and spacing variants."""
    k = keyword.strip()
    if not k:
        return False
    # Treat the common stand-up spellings as one user rule.
    if k.lower() in {"standup", "stand-up", "stand up"}:
        return bool(re.search(r"(?<!\w)stand[\s-]?up(?!\w)", text, re.IGNORECASE))
    # Exact word/phrase boundary:
    # If starts/ends with alphanumeric, require not preceded/followed by alphanumeric.
    # Otherwise require non-whitespace or string boundary.
    prefix = r"(?<!\w)" if re.match(r"\w", k[0]) else r"(?<!\S)"
    suffix = r"(?!\w)" if re.match(r"\w", k[-1]) else r"(?!\S)"
    if re.fullmatch(r"[a-zA-Z]{4,}", k):
        # Keep inflections tied to the complete rule word. For example,
        # "session" matches "sessions"; "party" matches "parties".
        forms = {k.lower(), k.lower() + "s", k.lower() + "es"}
        if k.lower().endswith("y") and k[-2].lower() not in "aeiou":
            forms.add(k.lower()[:-1] + "ies")
        if k.lower().endswith("e"):
            forms.update({k.lower() + "d", k.lower()[:-1] + "ing"})
        elif not k.lower().endswith("ing"):
            forms.update({k.lower() + "ed", k.lower() + "ing"})
        inner = "(?:" + "|".join(re.escape(form) for form in sorted(forms, key=len, reverse=True)) + ")"
    else:
        inner = re.escape(k.lower()).replace(r"\ ", r"[\s-]+")
        inner = inner.replace(r"\-", r"[\s-]+")
    pattern = prefix + inner + suffix
    if re.search(pattern, text, re.IGNORECASE):
        return True
    return False


def _uncertain_keyword_candidate(keyword: str, text: str, *, two_edits: bool = False) -> Optional[str]:
    """Return the message wording that nearly matches a rule."""
    rule_words = re.findall(r"[a-zA-Z]+", keyword.lower())
    if not rule_words or not all(re.fullmatch(r"[a-zA-Z]+", word) for word in rule_words):
        return None
    words = re.findall(r"[a-zA-Z]+", text.lower())
    width = len(rule_words)
    for start in range(len(words) - width + 1):
        candidate = words[start:start + width]
        differences = [(rule, found) for rule, found in zip(rule_words, candidate) if rule != found]
        if len(differences) != 1:
            continue
        rule, found = differences[0]
        if len(rule) < 6:
            continue
        if _one_edit_apart(rule, found):
            return ' '.join(candidate)
        if two_edits and len(rule) >= 9 and abs(len(rule) - len(found)) <= 2:
            # Two edits are deliberately review-only and require an explicit
            # scheduling verb in the message (checked by the caller).
            if _two_edits_apart(rule, found):
                return ' '.join(candidate)
    return None


def _uncertain_keyword_matches(keyword: str, text: str, *, two_edits: bool = False) -> bool:
    return _uncertain_keyword_candidate(keyword, text, two_edits=two_edits) is not None


def is_non_meeting_intent(text: str, prefs: Optional[UserPreferences] = None) -> bool:
    """
    Determines if a message represents a non-meeting (cancellations, negations,
    existence queries, completed past events, or recording requests).
    """
    # 1. Cancellations & Postponements
    if CANCELLATION_PATTERN.search(text):
        return True

    # 2. Negations & Unavailability
    if NEGATION_PATTERN.search(text):
        return True

    # 3. Existence Inquiries (asking if an event exists, vs proposing an event)
    if INQUIRY_PATTERN.search(text):
        return True

    # 4. Past events / summaries / recordings
    if PAST_EVENT_PATTERN.search(text):
        if re.search(r"\b(?:notes|minutes|recording|recap|summary|transcript)\s+(?:from|of|for)\b", text, re.IGNORECASE):
            return True
        if re.search(r"\b(?:was\s+(?:great|good|held|done|cancelled|productive)|ended|finished|concluded|already\s+(?:had|met|called))\b", text, re.IGNORECASE):
            if not re.search(r"\blet'?s\s+meet\b", text, re.IGNORECASE):
                return True
        if re.search(r"\b(?:yesterday|earlier\s+today|last\s+(?:week|month|year|monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b", text, re.IGNORECASE):
            if not re.search(r"\b(?:tomorrow|next\s+\w+)\b", text, re.IGNORECASE):
                return True

    return False


def should_scan(message: str, prefs: UserPreferences, *, allow_uncertain: bool = True) -> bool:
    """
    Decide if a message is worth scanning for meeting/event info.

    Uses the user's keyword lists, non-meeting intent filters, and email filters:
    - If HTML is present -> sanitize to clean text first
    - If promotional digest / newsletter / job alert -> skip (return False)
    - If non-meeting intent (cancelled, negated, query, past tense) -> skip (return False)
    - If any IGNORE keyword is found -> skip (return False)
    - If any TRIGGER keyword is found -> scan (return True)
    """
    if not message or not message.strip():
        return False

    clean_text = clean_html_to_text(message) if ("<" in message and ">" in message) else message.strip()
    if not clean_text:
        return False

    if is_promotional_or_digest(body=clean_text):
        return False

    # Check non-meeting intent early
    if is_non_meeting_intent(clean_text, prefs):
        return False

    text = clean_text.lower()

    # Requests to call/message someone through an app are ordinary communication
    casual_contact = re.search(
        r"\b(?:call|message|text|chat)\s+(?:me|him|her|them|us)\s+(?:on|via)\s+(?:whatsapp|phone|telegram)\b",
        text,
    )
    scheduling_context = re.search(
        r"\b(?:today|tonight|tomorrow|next\s+\w+|at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?|by\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?|scheduled?|appointment|deadline|reminder)\b",
        text,
    )
    if casual_contact and not scheduling_context:
        return False

    # Check ignore keywords first - they take priority
    if prefs.ignore_keywords:
        for keyword in prefs.ignore_keywords:
            if _keyword_matches(keyword, text):
                return False

    # Mask out non-meeting idioms and commercial logistics so their trigger words don't cause false positives
    masked_text = IDIOM_PATTERN.sub(" ", text)
    masked_text = LOGISTICS_PATTERN.sub(" ", masked_text)

    # Check scheduling signal
    ambiguous_triggers = {"call", "meet", "teams", "zoom", "discussion", "review", "talk", "session", "schedule", "scheduled"}
    schedule_signal = bool(re.search(
        r"\b(?:today|tonight|tomorrow|next\s+\w+|at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?|by\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?|starts?|begins?|attend|join|reminder|deadline|appointment|meeting|webinar|lecture|class|interview|presentation|training|defen[cs]e|exam|quiz|workshop)\b",
        masked_text,
    ) or re.search(r"https?://(?:meet\.google|[^\s]*zoom|teams\.microsoft|[^\s]*webex)", masked_text))

    # Check user-configured trigger keywords
    if prefs.trigger_keywords:
        sorted_triggers = sorted(prefs.trigger_keywords, key=lambda k: len(k.strip()), reverse=True)
        exact_matches = []
        for keyword in sorted_triggers:
            if _keyword_matches(keyword, masked_text):
                if keyword.strip().lower() in ambiguous_triggers and not schedule_signal:
                    continue
                exact_matches.append(keyword)
        generic_schedule = {"schedule", "scheduled"}
        if any(keyword.strip().lower() not in generic_schedule for keyword in exact_matches):
            return True

        # An exact scheduling verb must not hide a misspelled event rule.
        # All other exact event matches are safe to extract immediately.
        has_datetime = bool(schedule_signal and parse_time(masked_text) and parse_date(masked_text))
        if exact_matches and not has_datetime:
            return True
        if not allow_uncertain and not exact_matches:
            return False
        explicit_schedule = bool(re.search(
            r"\b(?:scheduled?|scheduling|invited?|attend|join|booked?|starts?|begins?)\b",
            masked_text,
        ))
        if exact_matches and has_datetime:
            uncertain_specific = any(
                _uncertain_keyword_matches(keyword, masked_text, two_edits=explicit_schedule)
                for keyword in sorted_triggers
                if keyword.strip().lower() not in generic_schedule
            )
            return allow_uncertain if uncertain_specific else True

        # Uncertain matches enter the saved-message review queue, but never
        # create a meeting or alarm. A date and time limit accidental matches.
        if allow_uncertain and has_datetime:
            for keyword in sorted_triggers:
                if _uncertain_keyword_matches(keyword, masked_text, two_edits=explicit_schedule):
                    return True

    return False


def explain_review(message: str, prefs: UserPreferences, *, reference_time: Optional[datetime] = None) -> dict:
    """Summarize the possible event and the uncertainty without inventing details."""
    clean = clean_html_to_text(message) if ('<' in message and '>' in message) else message.strip()
    masked = LOGISTICS_PATTERN.sub(' ', IDIOM_PATTERN.sub(' ', clean))
    rules = sorted(prefs.trigger_keywords, key=lambda rule: len(rule.strip()), reverse=True)
    exact = [rule for rule in rules if _keyword_matches(rule, masked)]
    explicit_schedule = bool(re.search(
        r"\b(?:scheduled?|scheduling|invited?|attend|join|booked?|starts?|begins?)\b",
        masked, re.IGNORECASE,
    ))
    possible = next((
        (rule, found)
        for rule in rules if rule not in exact
        for found in [_uncertain_keyword_candidate(rule, masked, two_edits=explicit_schedule)]
        if found
    ), None)
    clues = []
    if possible:
        clues.append(f'“{possible[1]}” may mean “{possible[0]}”, one of your event rules.')
    elif exact:
        clues.append(f'The message mentions “{exact[0]}”, one of your event rules.')
    try:
        date_value = parse_date(masked, reference_time=reference_time)
        time_value = parse_time(masked)
    except (ValueError, OverflowError):
        date_value = time_value = None
    if date_value:
        clues.append(f'Date clue: {date_value.strftime("%a, %b %d, %Y")}')
    if time_value:
        hour, minute = time_value
        clues.append(f'Time clue: {hour % 12 or 12}:{minute:02d} {"AM" if hour < 12 else "PM"}')
    event_rule = possible[0] if possible else next(
        (rule for rule in exact if rule.casefold() not in {'schedule', 'scheduled'}),
        'event',
    )
    event_name = event_rule.strip().lower()
    matched_word = possible[1] if possible else event_rule.strip()
    if re.fullmatch(r'[a-zA-Z]+', matched_word) and re.fullmatch(r'[a-zA-Z]+', event_name):
        context = re.search(r'\b([a-zA-Z]{3,})\s+' + re.escape(matched_word) + r'\b', masked, re.I)
        if context and context.group(1).casefold() in {
            'project', 'technical', 'team', 'daily', 'weekly', 'monthly',
            'client', 'customer', 'staff', 'group', 'research', 'design',
            'product', 'planning', 'engineering', 'finance', 'hiring',
        }:
            event_name = f'{context.group(1).lower()} {event_name}'
    event_phrase = ('an' if event_name[:1] in 'aeiou' else 'a') + ' ' + event_name
    date_phrase = date_value.strftime('%a, %b %d, %Y') if date_value else None
    time_phrase = (f'{time_value[0] % 12 or 12}:{time_value[1]:02d} '
                   f'{"AM" if time_value[0] < 12 else "PM"}') if time_value else None
    when = (f' on {date_phrase} at {time_phrase}' if date_phrase and time_phrase else
            f' on {date_phrase}' if date_phrase else
            f' at {time_phrase}' if time_phrase else '')
    application_deadline = event_rule.strip().casefold() == 'deadline' and bool(re.search(
        r'\b(?:apply|application|internship|job opening|vacancy)\b', masked, re.I,
    ))
    if application_deadline:
        reason = f'This looks like an application deadline{when}.'
    elif re.search(r'\b(?:are you available|would you be available|can you (?:join|attend|make it)|could you (?:join|attend)|invited? (?:you|to)|please (?:join|attend))\b', masked, re.I):
        reason = f'This reads like an invitation to {event_phrase}{when}.'
    elif re.search(r'\b(?:scheduled?|booked?|set (?:for|at)|starts?|begins?)\b', masked, re.I):
        reason = f'This sounds like {event_phrase} has been planned{when}.'
    else:
        reason = f'This may be about {event_phrase}{when}.'
    if possible:
        blocker = f'Cue could not be sure “{possible[1]}” means “{possible[0]}”, so it left the event for you to check.'
    elif exact:
        if date_value and not time_value:
            blocker = 'Cue found the date, but the message gives no time of day. Choose a time if you want a reminder.'
        elif time_value and not date_value:
            blocker = 'Cue found the time, but the message gives no date. Choose a date before saving it.'
        elif not date_value and not time_value:
            blocker = 'The message gives no clear date or time, so Cue cannot schedule it safely.'
        else:
            blocker = 'Cue could not reliably tell whether that date and time describe this event.'
    else:
        blocker = 'Cue could not confidently identify the event, so it left the decision to you.'
    return {'reason': reason, 'clues': clues, 'blocker': blocker,
            'basis': 'at_scan', 'version': 5}


def extract_title(message: str, prefs: Optional[UserPreferences] = None) -> str:
    """
    Auto-names the meeting title using the detected keyword.
    Prioritizes user-configured trigger keywords, checking longer phrases first.
    """
    if not message:
        return "Meeting"

    clean_text = clean_html_to_text(message) if ("<" in message and ">" in message) else message

    masked_text = IDIOM_PATTERN.sub(" ", clean_text)
    masked_text = LOGISTICS_PATTERN.sub(" ", masked_text)

    # 1. Check specific user-configured event names first. Scheduling verbs are
    # deferred so "scheduled ... stand-up" is titled "Stand-up", not "Schedule".
    if prefs and prefs.trigger_keywords:
        sorted_user_kws = sorted(prefs.trigger_keywords, key=lambda k: len(k.strip()), reverse=True)
        for kw in sorted_user_kws:
            if kw.strip().lower() in {"schedule", "scheduled"}:
                continue
            if _keyword_matches(kw, masked_text):
                cleaned = kw.strip().title()
                if cleaned.lower() in {"standup", "stand-up", "stand up"}:
                    return "Stand-up"
                if cleaned in ("1:1", "1-On-1", "One-On-One", "1 On 1"):
                    return "1-on-1 Call"
                if cleaned.lower() == "scheduled":
                    return "Schedule"
                return _with_event_context(cleaned, masked_text)

    # 2. Check prioritized standard keywords
    standard_keywords = [
        "google meet", "zoom call", "teams call", "video call", "team sync",
        "project review", "team meeting", "office hours", "catch-up", "catch up",
        "stand-up", "stand up", "standup", "1-on-1", "1:1", "one-on-one", "1 on 1",
        "interview", "webinar", "workshop", "presentation", "demo", "lecture",
        "class", "appointment", "huddle", "sync", "schedule", "scheduled",
        "reminder", "deadline", "training", "consultation", "briefing",
        "tutorial", "discussion", "session", "meeting", "call", "exam",
        "quiz", "test", "hangout", "review", "talk", "zoom", "teams", "meet"
    ]

    for kw in standard_keywords:
        if _keyword_matches(kw, masked_text):
            cleaned = kw.strip().title()
            if cleaned in ("1:1", "1-On-1", "One-On-One", "1 On 1"):
                return "1-on-1 Call"
            if cleaned == "Scheduled":
                return "Schedule"
            return _with_event_context(cleaned, masked_text)

    return "Meeting"


def _with_event_context(title: str, message: str) -> str:
    """Keep a short, explicit event phrase without absorbing date/time wording."""
    match = re.search(rf'(?<!\w){re.escape(title)}(?!\w)', message, flags=re.I)
    if not match:
        return title
    tail = message[match.end():]
    context = re.match(r'^\s+(with|for|about)\s+([A-Za-z][A-Za-z\s\'\-]{0,90})', tail, flags=re.I)
    if not context:
        return title
    words = context.group(2).split()
    stop = {'today', 'tomorrow', 'tonight', 'next', 'at', 'by', 'on', 'in', 'from', 'before', 'after', 'starting'}
    kept = []
    for word in words[:7]:
        if word.lower() in stop:
            break
        kept.append(word)
    if not kept:
        return title
    matched_title = match.group(0).strip()
    return f"{matched_title[:1].upper() + matched_title[1:]} {context.group(1).lower()} {' '.join(kept)}"


def suggest_review_title(message: str, prefs: UserPreferences) -> str:
    """Use a likely misspelled user rule as an editable review title."""
    title = extract_title(message, prefs)
    if title not in {"Meeting", "Schedule"}:
        return title
    for keyword in sorted(prefs.trigger_keywords, key=lambda rule: len(rule.strip()), reverse=True):
        if keyword.strip().lower() in {"schedule", "scheduled"}:
            continue
        if _uncertain_keyword_matches(keyword, message):
            return keyword.strip().title()
    return title


def _is_time_expression(text: str) -> bool:
    """Check if a string is actually a time or date, not a location."""
    stripped = text.strip().rstrip("?.,!;")
    if not stripped:
        return True
    if TIME_12H.search(stripped) or TIME_24H.search(stripped):
        return True
    if DAY_NAME.search(stripped) or MONTH_DAY.search(stripped) or DAY_MONTH.search(stripped) or RELATIVE_DAY.search(stripped):
        return True
    time_words = {"today", "tomorrow", "tonight", "yesterday", "morning", "afternoon", "evening", "night", "now", "soon", "am", "pm", "hour", "hours", "min", "mins", "minutes", "noon", "midnight"}
    words = set(re.findall(r"[a-zA-Z]+", stripped.lower()))
    if words and words.issubset(time_words):
        return True
    return False


def extract_location(message: str) -> Optional[str]:
    """
    Try to find a meeting location in the message (physical venues, room numbers, online URLs, or platform mentions).
    Returns None if no location is specified.
    """
    if not message:
        return None

    conf_match = MEETING_URL_PATTERN.search(message)
    if conf_match:
        return conf_match.group(0).strip().rstrip(".,;)]")

    for u_match in URL_PATTERN.finditer(message):
        u = u_match.group(0).strip().rstrip(".,;)]")
        if is_valid_location_url(u):
            if not any(x in u.lower() for x in ["unsubscribe", "optout", "preferences", "share", "facebook", "twitter", "linkedin"]):
                return u

    explicit_match = LOCATION_EXPLICIT.search(message)
    if explicit_match:
        loc = explicit_match.group(1).strip().rstrip(".,;)]")
        if loc and len(loc) < 60 and not _is_time_expression(loc):
            return loc

    addr_match = PHYSICAL_ADDRESS.search(message)
    if addr_match:
        loc = addr_match.group(1).strip().rstrip(".,;)]")
        if loc and len(loc) < 80:
            return loc

    venue_match = PHYSICAL_VENUE.search(message)
    if venue_match:
        loc = venue_match.group(1).strip().rstrip(".,;)]")
        if loc and len(loc) < 60 and not _is_time_expression(loc):
            return loc

    plat_match = PLATFORM_MENTION.search(message)
    if plat_match:
        raw_plat = plat_match.group(1).strip().lower()
        if "zoom" in raw_plat:
            return "Zoom"
        elif "google meet" in raw_plat or "meet" in raw_plat:
            return "Google Meet"
        elif "teams" in raw_plat:
            return "Microsoft Teams"
        elif "skype" in raw_plat:
            return "Skype"
        elif "discord" in raw_plat:
            return "Discord"
        elif "webex" in raw_plat:
            return "Webex"
        elif "slack" in raw_plat:
            return "Slack Huddle"
        return plat_match.group(1).strip().title()

    in_match = LOCATION_IN.search(message)
    if in_match:
        location = in_match.group(1).strip().rstrip(".,;)]")
        if len(location) < 40 and not _is_time_expression(location):
            if not any(stop in location.lower() for stop in ["http", "www", "<", ">", "the following", "this week", "next week", "a message", "a meeting"]):
                return location

    at_match = LOCATION_AT.search(message)
    if at_match:
        location = at_match.group(1).strip().rstrip(".,;)]")
        if len(location) < 40 and not _is_time_expression(location):
            if not any(stop in location.lower() for stop in ["http", "www", "<", ">", "the following", "this week", "next week", "a message", "a meeting"]):
                return location

    return None


def extract_meetings(
    message: str,
    prefs: UserPreferences,
    source: str = "unknown",
    sender: Optional[str] = None,
    group_name: Optional[str] = None,
    reference_time: Optional[datetime] = None
) -> list[Meeting]:
    """
    THE MAIN FUNCTION - extracts meeting information from incoming messages.
    Supports HTML sanitization, newsletter filtering, non-meeting intent guards, and exact meeting dates.
    """
    if not message or not message.strip():
        return []

    if is_promotional_or_digest(sender=sender or "", body=message):
        return []

    clean_msg = clean_html_to_text(message) if ("<" in message and ">" in message) else message.strip()
    if not clean_msg:
        return []

    # Guard against non-meeting intent (cancellations, negations, inquiries, past events)
    if is_non_meeting_intent(clean_msg, prefs):
        # Check if the message contains a contrastive clause proposing a valid alternative
        parts = re.split(
            r"(?:\r?\n|;|\.\s+|\s+(?:but|however|instead)\s+|,\s*(?:and\s+)?(?:let'?s|let\s+us|can\s+we|could\s+we|how\s+about|instead)\s+)",
            clean_msg,
            flags=re.IGNORECASE
        )
        if len(parts) > 1:
            for part in parts:
                part = part.strip()
                if not part or part == clean_msg:
                    continue
                if not is_non_meeting_intent(part, prefs):
                    clause_meetings = extract_meetings(
                        part, prefs, source=source, sender=sender,
                        group_name=group_name, reference_time=reference_time
                    )
                    if clause_meetings:
                        return clause_meetings
        return []

    if not should_scan(clean_msg, prefs, allow_uncertain=False):
        return []

    # Parse date and time
    try:
        starts_at, ends_at = parse_datetime_range(clean_msg, reference_time=reference_time)
    except (ValueError, OverflowError):
        starts_at, ends_at = None, None

    if starts_at is None:
        # Check if message contains multiple clauses where one clause has a future date/time
        parts = re.split(
            r"(?:\r?\n|;|\.\s+|\s+(?:but|however|instead)\s+|,\s*(?:and\s+)?(?:let'?s|let\s+us|can\s+we|could\s+we|how\s+about|instead)\s+)",
            clean_msg,
            flags=re.IGNORECASE
        )
        if len(parts) > 1:
            for part in parts:
                part = part.strip()
                if not part or part == clean_msg:
                    continue
                clause_meetings = extract_meetings(
                    part, prefs, source=source, sender=sender,
                    group_name=group_name, reference_time=reference_time
                )
                if clause_meetings:
                    return clause_meetings
        return []

    # Guard against casual trigger words (like 'class', 'session', 'review') with NO explicit time
    found_time = parse_time(clean_msg)
    title_raw = extract_title(clean_msg, prefs)
    if not found_time and title_raw.lower() in ("class", "session", "review", "talk", "presentation"):
        if not any(k in clean_msg.lower() for k in ["scheduled", "reminder", "deadline", "tomorrow", "next", "zoom", "teams", "meet", "calendar"]):
            return []

    title = title_raw
    location = extract_location(clean_msg)

    # Attribution handling for group and 1-on-1 chats
    clean_sender = sender.strip() if sender and sender.strip() else None
    clean_group = group_name.strip() if group_name and group_name.strip() else None

    if clean_sender:
        clean_sender = re.sub(r"\s*\((.*?)\)$", lambda m: "" if m.group(1).strip().lower() in clean_sender.lower() else m.group(0), clean_sender).strip()
        m_dup = re.match(r"^(.*?)\s*[\(\[]\s*\1\s*[\)\]]$", clean_sender, flags=re.IGNORECASE)
        if m_dup:
            clean_sender = m_dup.group(1).strip()

    if clean_group and clean_sender and clean_sender.lower() == clean_group.lower():
        clean_group = None

    if clean_sender and clean_group:
        source = f"{source}:{clean_sender} @ {clean_group}"
    elif clean_sender:
        source = f"{source}:{clean_sender}"
    elif clean_group:
        source = f"{source}:{clean_group}"

    status = "confirmed" if prefs.auto_alarm else "pending"

    meeting = Meeting(
        title=title,
        starts_at=starts_at,
        ends_at=ends_at,
        source=source,
        original_message=clean_msg,
        location=location,
        status=status,
    )

    return [meeting]
