"""Discovery notifications are one-shot prompts, never alarm retries."""
def owner(update):
    return update.meeting.user if update.meeting_id else update.message.user

def actionable(update, now):
    if update.message_id:
        message = update.message
        return not message.review_dismissed_at and not message.extracted_meetings.exists() and not message.meeting_evidence.exists()
    meeting = update.meeting
    if meeting.starts_at_dt and meeting.starts_at_dt < now: return False
    return meeting.status == ('confirmed' if update.kind == 'alarm_set' else 'pending')

def content(update):
    if update.message_id:
        return ('Needs review', 'A detected message needs a date, time or other details. Review it in Cue.',
                f'/inbox?tab=review&message={update.message_id}')
    meeting = update.meeting
    if update.kind == 'alarm_set':
        return (f'Alarm set · {meeting.title}', f'Reminder ready for {meeting.starts_at_display}.', f'/schedule?meeting={meeting.pk}')
    return (f'Detected · {meeting.title}', f'{meeting.starts_at_display}. Approve to set an alarm.', f'/inbox?meeting={meeting.pk}')
