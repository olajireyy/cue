"""Run with python manage.py cue_worker (or --once for a single scan)."""
import time

from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.db import OperationalError
from dashboard.email_scanner import worker_tick
from dashboard.push_notifications import dispatch_due_pushes, dispatch_meeting_pushes
from dashboard.native_push import dispatch_due_native_pushes, dispatch_meeting_native_pushes
from dashboard.desktop_alarms import dispatch_due_desktop_alarms
from dashboard.worker_lock import worker_lock


class Command(BaseCommand):
    help = 'Scan active email accounts and deliver due Web Push alarms.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')
        parser.add_argument('--interval', type=int, default=60)
        parser.add_argument('--alarm-interval', type=int, default=10)
        parser.add_argument('--desktop-alerts', action='store_true')

    def handle(self, *args, **options):
        if options['interval'] < 10:
            raise CommandError('The interval must be at least 10 seconds.')
        if options['alarm_interval'] < 5:
            raise CommandError('The alarm interval must be at least 5 seconds.')
        with worker_lock(settings.BASE_DIR / '.cue-worker.lock') as acquired:
            if not acquired:
                self.stdout.write('A Cue email worker is already running for this project.')
                return
            self.run_loop(options)

    def run_loop(self, options):
        self.stdout.write('Cue email and push worker started. Stop with Ctrl+C.')
        next_email_scan = 0.0
        try:
            while True:
                try:
                    pushed = dispatch_due_pushes()
                except OperationalError:
                    self.stderr.write('Database temporarily unavailable; retrying alarm delivery.')
                    pushed = 0
                if pushed:
                    self.stdout.write(f'Push delivery complete: {pushed} due alarm(s).')
                meeting_pushed = dispatch_meeting_pushes()
                if meeting_pushed:
                    self.stdout.write(f'Web meeting updates delivered: {meeting_pushed}.')
                try:
                    native_pushed = dispatch_due_native_pushes()
                except OperationalError:
                    self.stderr.write('Database temporarily unavailable; retrying native alarm delivery.')
                    native_pushed = 0
                if native_pushed:
                    self.stdout.write(f'Native push delivery complete: {native_pushed} device alarm(s).')
                native_updates = dispatch_meeting_native_pushes()
                if native_updates:
                    self.stdout.write(f'Native meeting updates delivered: {native_updates}.')
                if options['desktop_alerts']:
                    shown = dispatch_due_desktop_alarms()
                    if shown:
                        self.stdout.write(f'Desktop alarm window opened: {shown}.')

                errors = []
                now = time.monotonic()
                if options['once'] or now >= next_email_scan:
                    try:
                        found, errors = worker_tick()
                    except OperationalError:
                        self.stderr.write('Database temporarily unavailable; retrying next email scan.')
                        found, errors = 0, ['database']
                    self.stdout.write(f'Scan complete: {found} new events; {len(errors)} account errors.')
                    next_email_scan = now + options['interval']
                if options['once']:
                    if errors:
                        raise CommandError('Some accounts failed to scan. Their cursors were retained.')
                    return
                time.sleep(options['alarm_interval'])
        except KeyboardInterrupt:
            self.stdout.write('Cue email worker stopped.')
