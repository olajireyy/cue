"""Shared validation and inheritance for every alarm delivery path."""
SOUNDS = ('morning', 'crystal', 'cue', 'soft', 'urgent', 'radar', 'siren', 'pulse')
DEFAULTS = dict(sound_enabled=True, alarm_sound='morning', notification_sound='cue', snooze_minutes=5, repeat_chime=True, immersive_alarm=True)

def validate_options(values):
    if not isinstance(values, dict) or set(values) - set(DEFAULTS):
        raise ValueError('Unknown alarm setting.')
    for key, value in values.items():
        if key in ('alarm_sound', 'notification_sound'):
            if value not in SOUNDS: raise ValueError('Choose a valid sound.')
        elif key == 'snooze_minutes':
            if type(value) is not int or not 1 <= value <= 1440: raise ValueError('Snooze must be 1 to 1440 whole minutes.')
        elif type(value) is not bool: raise ValueError('Alarm switches must be true or false.')
    return values

def effective_options(meeting=None, pref=None):
    if pref is None and meeting is not None:
        from dashboard.models import UserPreference
        pref = UserPreference.objects.filter(user_id=meeting.user_id).first()
    result = {key: getattr(pref, key, default) for key, default in DEFAULTS.items()}
    result.update((meeting.alarm_options or {}) if meeting else {})
    return result
