"""Shared validation and inheritance for every alarm delivery path."""
SOUNDS = ('morning', 'crystal', 'cue', 'soft', 'urgent', 'radar', 'siren', 'pulse')
DEFAULTS = dict(sound_enabled=True, alarm_sound='morning', notification_sound='cue', snooze_minutes=5, repeat_chime=True, immersive_alarm=True, notification_duration_seconds=3, alarm_duration_seconds=60, missed_alarm_retries=2, vibration_enabled=True)

def validate_options(values, user=None):
    if not isinstance(values, dict) or set(values) - set(DEFAULTS):
        raise ValueError('Unknown alarm setting.')
    for key, value in values.items():
        if key in ('alarm_sound', 'notification_sound'):
            if value not in SOUNDS:
                from dashboard.models import CustomSound
                import uuid
                try: identity=uuid.UUID(value.removeprefix('custom_')) if isinstance(value,str) and value.startswith('custom_') else None
                except ValueError: identity=None
                if not identity or user is None or not CustomSound.objects.filter(pk=identity,user=user).exists(): raise ValueError('Choose one of your saved sounds.')
        elif key in ('notification_duration_seconds','alarm_duration_seconds','missed_alarm_retries'):
            limits={'notification_duration_seconds':(0,10),'alarm_duration_seconds':(5,120),'missed_alarm_retries':(0,2)}
            low,high=limits[key]
            if type(value) is not int or not low <= value <= high: raise ValueError(f'{key.replace("_"," ")} must be {low} to {high}.')
        elif key == 'snooze_minutes':
            if type(value) is not int or not 1 <= value <= 1440: raise ValueError('Snooze must be 1 to 1440 whole minutes.')
        elif type(value) is not bool: raise ValueError('Alarm switches must be true or false.')
    return values

def effective_options(meeting=None, pref=None):
    if pref is None and meeting is not None:
        from dashboard.models import UserPreference
        pref = UserPreference.objects.filter(user_id=meeting.user_id).first()
    result = {key: getattr(pref, key, default) for key, default in DEFAULTS.items()}
    result.update(getattr(pref, "delivery_options", {}) or {})
    result.update((meeting.alarm_options or {}) if meeting else {})
    return result


def event_countdown(starts_at, now=None):
    from django.utils import timezone
    from dashboard.models import _to_aware_dt
    import math
    seconds = (_to_aware_dt(starts_at) - (now or timezone.now())).total_seconds()
    if seconds <= 0: return 'Event now'
    minutes = math.ceil(seconds / 60)
    if minutes >= 1440:
        value = minutes // 1440; unit = 'day'
    elif minutes >= 60:
        value = minutes // 60; unit = 'hour'
    else:
        value = minutes; unit = 'minute'
    return f"Event in {value} {unit}{'' if value == 1 else 's'}"
