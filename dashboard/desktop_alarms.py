"""Launch Windows alarm windows from the locally supervised Cue worker."""
import logging
import platform
import subprocess
import sys
from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone

from dashboard.models import Alarm, _to_aware_dt

logger = logging.getLogger(__name__)


def dispatch_due_desktop_alarms(now=None):
    if platform.system() != 'Windows':
        return 0
    now = now or datetime.now()
    due = Alarm.objects.filter(
        meeting__status='confirmed', triggered=0, desktop_alerted_at__isnull=True,
        remind_at__lte=_to_aware_dt(now),
    ).select_related('meeting', 'meeting__user')
    launched = 0
    for alarm in due:
        starts_at = alarm.meeting.starts_at_dt
        if starts_at and starts_at < now - timedelta(minutes=15):
            alarm.desktop_alerted_at = timezone.now()
            alarm.save(update_fields=['desktop_alerted_at'])
            continue
        alarm.desktop_alerted_at = timezone.now()
        alarm.save(update_fields=['desktop_alerted_at'])
        try:
            subprocess.Popen(
                [sys.executable, '-B', 'manage.py', 'cue_desktop_alarm', str(alarm.pk)],
                cwd=settings.BASE_DIR,
                creationflags=getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0),
            )
            launched += 1
        except OSError:
            alarm.desktop_alerted_at = None
            alarm.save(update_fields=['desktop_alerted_at'])
            logger.exception('Could not launch desktop alarm id=%s', alarm.pk)
    return launched
