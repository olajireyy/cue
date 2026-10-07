from datetime import timedelta

from django.db import migrations, models
from django.db.models import Q
from django.utils import timezone


def cap_advance_alerts(apps, schema_editor):
    Preference = apps.get_model('dashboard', 'UserPreference')
    Meeting = apps.get_model('dashboard', 'Meeting')
    Alarm = apps.get_model('dashboard', 'Alarm')
    old_default_users = set(Preference.objects.filter(reminder_minutes_before__gt=30).values_list('user_id', flat=True))
    affected = Meeting.objects.filter(status='confirmed').filter(
        Q(reminder_lead_minutes__gt=30) |
        Q(reminder_lead_minutes__isnull=True, user_id__in=old_default_users)
    ).values_list('pk', 'starts_at')
    now = timezone.now()
    for meeting_id, starts_at in affected.iterator():
        if starts_at is None or starts_at <= now:
            continue
        # Preserve handled and snoozed alerts; turn only untouched early
        # advance alarms into ordinary reminders.
        Alarm.objects.filter(meeting_id=meeting_id, kind='heads_up', triggered=False,
                             snoozed_at__isnull=True, remind_at__gt=now).update(kind='reminder')
        at = starts_at - timedelta(minutes=30)
        if at <= now:
            continue
        existing = Alarm.objects.filter(meeting_id=meeting_id, remind_at=at).first()
        if existing is None:
            Alarm.objects.create(meeting_id=meeting_id, remind_at=at, kind='heads_up')
        elif not existing.triggered and existing.snoozed_at is None:
            Alarm.objects.filter(pk=existing.pk).update(kind='heads_up')
    Preference.objects.filter(reminder_minutes_before__gt=30).update(reminder_minutes_before=30)
    Meeting.objects.filter(reminder_lead_minutes__gt=30).update(reminder_lead_minutes=30)


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0032_remove_userpreference_pref_alarm_sound_valid_and_more')]

    operations = [
        migrations.RunPython(cap_advance_alerts, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='userpreference',
            constraint=models.CheckConstraint(condition=models.Q(reminder_minutes_before__lte=30), name='pref_advance_max_30m'),
        ),
        migrations.AddConstraint(
            model_name='meeting',
            constraint=models.CheckConstraint(condition=models.Q(reminder_lead_minutes__isnull=True) | models.Q(reminder_lead_minutes__lte=30), name='meeting_advance_max_30m'),
        ),
    ]
