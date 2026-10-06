# -*- coding: utf-8 -*-
"""
date_parser.py - Converts text like "tomorrow at 3pm" into actual datetime objects.

This module uses regex patterns to find dates and times
in raw text, then converts them into Python datetime objects that we can
use to set alarms.
"""

from datetime import datetime, timedelta, date
from typing import Optional
import re

from cue.extractor.patterns import (
    TIME_12H,
    TIME_24H,
    TIME_RANGE,
    TIME_PREP,
    RELATIVE_DAY_AFTER,
    RELATIVE_DAY,
    NEXT_DAY,
    DAY_NAME,
    RELATIVE_OFFSET,
    NUMERIC_DATE,
    MONTH_DAY,
    DAY_MONTH,
)


MONTH_MAP = {
    'january': 1, 'jan': 1,
    'february': 2, 'feb': 2,
    'march': 3, 'mar': 3,
    'april': 4, 'apr': 4,
    'may': 5,
    'june': 6, 'jun': 6,
    'july': 7, 'jul': 7,
    'august': 8, 'aug': 8,
    'september': 9, 'sept': 9, 'sep': 9,
    'october': 10, 'oct': 10,
    'november': 11, 'nov': 11,
    'december': 12, 'dec': 12,
}

DAY_MAP = {
    'monday': 0, 'mon': 0,
    'tuesday': 1, 'tue': 1,
    'wednesday': 2, 'wed': 2,
    'thursday': 3, 'thu': 3,
    'friday': 4, 'fri': 4,
    'saturday': 5, 'sat': 5,
    'sunday': 6, 'sun': 6,
}


def parse_time_range(text: str) -> Optional[tuple[tuple[int, int], tuple[int, int]]]:
    match = TIME_RANGE.search(text)
    if not match:
        return None

    h1 = int(match.group(1))
    m1 = int(match.group(2) or 0)
    p1 = match.group(3).lower() if match.group(3) else None

    h2 = int(match.group(4))
    m2 = int(match.group(5) or 0)
    p2 = match.group(6).lower() if match.group(6) else None

    if not p1 and p2:
        p1 = p2
        if p2 == 'pm' and h1 > h2 and h1 != 12:
            p1 = 'am'

    if p1 == 'pm' and h1 != 12:
        h1 += 12
    elif p1 == 'am' and h1 == 12:
        h1 = 0

    if p2 == 'pm' and h2 != 12:
        h2 += 12
    elif p2 == 'am' and h2 == 12:
        h2 = 0

    return ((h1, m1), (h2, m2))


def parse_time(text: str) -> Optional[tuple[int, int]]:
    range_res = parse_time_range(text)
    if range_res:
        return range_res[0]

    match = TIME_12H.search(text)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        period = match.group(3).lower()

        if not 0 <= minute <= 59:
            return None
        # "22:00 PM" mixes 24-hour and 12-hour notation. The clock itself is
        # unambiguous, so keep 22:00 and ignore the redundant suffix.
        if hour > 12 and match.group(2) is not None and hour <= 23:
            return (hour, minute)
        if not 1 <= hour <= 12:
            return None

        if period == 'pm' and hour != 12:
            hour += 12
        elif period == 'am' and hour == 12:
            hour = 0

        return (hour, minute)

    match = TIME_24H.search(text)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2))

        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return (hour, minute)

    prep_match = TIME_PREP.search(text)
    if prep_match:
        hour = int(prep_match.group(1))
        minute = int(prep_match.group(2) or 0)

        t_lower = re.sub(r"\bgood\s+(?:morning|afternoon|evening|night)\b", "", text.lower())
        has_pm = bool(re.search(r"\b(pm|p\.m\.|afternoon|evening|tonight|night)\b", t_lower))
        has_am = bool(re.search(r"\b(am|a\.m\.|morning)\b", t_lower))

        if has_pm:
            if 1 <= hour <= 11:
                hour += 12
        elif has_am:
            if hour == 12:
                hour = 0
        else:
            if 1 <= hour <= 6:
                hour += 12

        return (hour, minute)

    return None


def parse_date(text: str, reference_time: Optional[datetime] = None) -> Optional[date]:
    today = (reference_time or datetime.now()).date()

    match_after = RELATIVE_DAY_AFTER.search(text)
    if match_after:
        return today + timedelta(days=2)

    match = RELATIVE_DAY.search(text)
    if match:
        word = match.group(1).lower()
        if word == 'tomorrow':
            return today + timedelta(days=1)
        elif word == 'yesterday':
            return today - timedelta(days=1)
        else:
            return today

    next_match = NEXT_DAY.search(text)
    if next_match:
        day_name = next_match.group(1).lower()
        target_weekday = DAY_MAP[day_name]
        days_ahead = (target_weekday - today.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7
        return today + timedelta(days=days_ahead)

    match = DAY_NAME.search(text)
    if match:
        day_name = match.group(1).lower()
        target_weekday = DAY_MAP[day_name]
        days_ahead = (target_weekday - today.weekday()) % 7
        return today + timedelta(days=days_ahead)

    num_match = NUMERIC_DATE.search(text)
    if num_match:
        try:
            if num_match.group(1) and num_match.group(2) and num_match.group(3):
                y, m, d = int(num_match.group(1)), int(num_match.group(2)), int(num_match.group(3))
                return date(y, m, d)
            elif num_match.group(4) and num_match.group(5) and num_match.group(6):
                p1, p2, y = int(num_match.group(4)), int(num_match.group(5)), int(num_match.group(6))
                if p1 > 12:
                    return date(y, p2, p1)
                else:
                    return date(y, p1, p2)
        except Exception:
            pass

    match = MONTH_DAY.search(text)
    if match:
        month_name = match.group(1).lower().rstrip('.')
        day = int(match.group(2))
        month = MONTH_MAP.get(month_name, 1)
        year_str = match.group(3)
        year = int(year_str) if year_str else today.year
        try:
            result = date(year, month, day)
            if not year_str and result < today:
                result = date(year + 1, month, day)
            return result
        except ValueError:
            pass

    match = DAY_MONTH.search(text)
    if match:
        day = int(match.group(1))
        month_name = match.group(2).lower().rstrip('.')
        month = MONTH_MAP.get(month_name, 1)
        year_str = match.group(3)
        year = int(year_str) if year_str else today.year
        try:
            result = date(year, month, day)
            if not year_str and result < today:
                result = date(year + 1, month, day)
            return result
        except ValueError:
            pass

    return None


def parse_datetime_range(text: str, reference_time: Optional[datetime] = None) -> tuple[Optional[datetime], Optional[datetime]]:
    now = reference_time or datetime.now()
    today = now.date()

    offset_match = RELATIVE_OFFSET.search(text)
    if offset_match:
        amount = int(offset_match.group(1))
        unit = offset_match.group(2).lower()
        if 'min' in unit:
            return (now + timedelta(minutes=amount), None)
        elif 'hour' in unit or 'hr' in unit:
            return (now + timedelta(hours=amount), None)

    range_result = parse_time_range(text)
    time_result = range_result[0] if range_result else parse_time(text)
    end_time_result = range_result[1] if range_result else None
    date_result = parse_date(text, reference_time=now)

    # CASE 1: Found both date and time
    if date_result and time_result:
        hour, minute = time_result
        starts_at = datetime(
            year=date_result.year,
            month=date_result.month,
            day=date_result.day,
            hour=hour,
            minute=minute
        )

        # A bare time explicitly for today, entered after noon, refers to the
        # remaining evening occurrence. Never reinterpret explicit AM/24h times
        # or historical wording, and never move an explicit today to tomorrow.
        explicit_period = re.search(r"\b(?:a\.?m\.?|p\.?m\.?|morning|afternoon|evening|night|tonight|earlier|already|was|had|hrs?|hours?)\b", text, re.I)
        clock = re.search(r"\b(\d{1,2}):\d{2}\b", text)
        leading_zero = clock and clock.group(1).startswith('0')
        if (not range_result and date_result == today and now.hour >= 12
                and re.search(r"\btoday\b", text, re.I) and not explicit_period
                and not leading_zero and 1 <= hour <= 11 and starts_at < now
                and starts_at + timedelta(hours=12) >= now):
            starts_at += timedelta(hours=12)

        if starts_at < now and (date_result < today or re.search(r"\b(?:yesterday|last\s+\w+)\b", text, re.IGNORECASE)):
            return (None, None)

        ends_at = None
        if end_time_result:
            eh, em = end_time_result
            ends_at = datetime(
                year=date_result.year,
                month=date_result.month,
                day=date_result.day,
                hour=eh,
                minute=em
            )
        if ends_at is not None and ends_at < starts_at:
            ends_at += timedelta(days=1)
        return (starts_at, ends_at)

    # CASE 2: Found time but no date - assume today or tomorrow
    if time_result and not date_result:
        if re.search(r"\b(?:earlier\s+today|this\s+morning|already|was\s+great|had\s+a)\b", text, re.IGNORECASE):
            return (None, None)

        hour, minute = time_result
        starts_at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if starts_at < now:
            starts_at += timedelta(days=1)
        ends_at = None
        if end_time_result:
            eh, em = end_time_result
            ends_at = starts_at.replace(hour=eh, minute=em, second=0, microsecond=0)
            if ends_at < starts_at:
                ends_at += timedelta(days=1)
        if ends_at is not None and ends_at < starts_at:
            ends_at += timedelta(days=1)
        return (starts_at, ends_at)

    # CASE 3: A date without a time is incomplete
    if date_result and not time_result:
        return (None, None)

    return (None, None)


def parse_datetime(text: str) -> Optional[datetime]:
    starts_at, _ = parse_datetime_range(text)
    return starts_at
