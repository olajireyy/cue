import os
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from dashboard.whatsapp_linking import LinkingError, get_whatsapp_status, link_session


class Command(BaseCommand):
    help = 'Restore saved WhatsApp sessions whose background worker is not running.'

    def handle(self, *args, **options):
        restored = 0
        data_dir = Path(os.getenv('CUE_DATA_DIR', settings.BASE_DIR)).resolve()
        user_ids = set()
        if settings.CUE_WHATSAPP_TRANSPORT == 'socket':
            from dashboard.models import WhatsAppSocketSession
            user_ids.update(WhatsAppSocketSession.objects.values_list('user_id', flat=True))
        for path in data_dir.glob('whatsapp_session_*'):
            try:
                user_id = int(path.name.rsplit('_', 1)[1])
            except (IndexError, ValueError):
                continue
            user_ids.add(user_id)
        for user_id in sorted(user_ids):
            if not get_user_model().objects.filter(pk=user_id).exists():
                continue
            status = get_whatsapp_status(user_id)
            if not status['has_saved'] or status['daemon_running'] or status['daemon_status'] == 'unavailable':
                continue
            try:
                link_session(user_id, 'restart')
                restored += 1
                self.stdout.write(f'Restoring WhatsApp for user {user_id}.')
            except (LinkingError, OSError) as exc:
                self.stderr.write(f'Could not restore WhatsApp for user {user_id}: {exc}')
        if not restored:
            self.stdout.write('No stopped WhatsApp sessions needed restoration.')
