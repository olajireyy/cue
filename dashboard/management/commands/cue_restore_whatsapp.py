from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from dashboard.models import WhatsAppSocketSession
from dashboard.whatsapp_linking import LinkingError, get_whatsapp_status, link_session


class Command(BaseCommand):
    help = 'Restore saved WhatsApp sessions whose background worker is not running.'

    def handle(self, *args, **options):
        restored = 0
        user_ids = WhatsAppSocketSession.objects.values_list('user_id', flat=True)
        for user_id in sorted(user_ids):
            if not get_user_model().objects.filter(pk=user_id).exists():
                continue
            status = get_whatsapp_status(user_id)
            if not status['has_saved'] or status['daemon_running']:
                continue
            try:
                link_session(user_id, 'restart')
                restored += 1
                self.stdout.write(f'Restoring WhatsApp for user {user_id}.')
            except (LinkingError, OSError) as exc:
                self.stderr.write(f'Could not restore WhatsApp for user {user_id}: {exc}')
        if not restored:
            self.stdout.write('No stopped WhatsApp sessions needed restoration.')
