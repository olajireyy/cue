import os
import threading
from unittest.mock import patch

from django.test import SimpleTestCase

from dashboard.cron import CronRunner, _database_tick_lock


class CronEndpointTests(SimpleTestCase):
    def test_endpoint_queues_work_without_waiting_for_it(self):
        with patch.dict(os.environ, {'CUE_CRON_TOKEN': 'test-token'}), \
             patch('dashboard.cron.cron_runner.queue', return_value=True):
            response = self.client.post('/api/internal/cron/tick/',
                                        HTTP_AUTHORIZATION='Bearer test-token')
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json()['status'], 'queued')

    def test_endpoint_reports_overlapping_run_without_starting_another(self):
        with patch.dict(os.environ, {'CUE_CRON_TOKEN': 'test-token'}), \
             patch('dashboard.cron.cron_runner.queue', return_value=False):
            response = self.client.post('/api/internal/cron/tick/',
                                        HTTP_AUTHORIZATION='Bearer test-token')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'already_running')

    def test_endpoint_still_requires_token_and_post(self):
        self.assertEqual(self.client.post('/api/internal/cron/tick/').status_code, 401)
        with patch.dict(os.environ, {'CUE_CRON_TOKEN': 'test-token'}):
            self.assertEqual(self.client.get('/api/internal/cron/tick/',
                                             HTTP_AUTHORIZATION='Bearer test-token').status_code, 405)


class CronRunnerTests(SimpleTestCase):
    def test_postgres_lock_skips_another_process_and_releases_owned_lock(self):
        from unittest.mock import MagicMock

        db = MagicMock(vendor='postgresql')
        cursor = db.cursor.return_value.__enter__.return_value
        cursor.fetchone.side_effect = [(False,), (True,)]
        with patch('dashboard.cron.connection', db):
            with _database_tick_lock() as acquired:
                self.assertFalse(acquired)
            with _database_tick_lock() as acquired:
                self.assertTrue(acquired)
        self.assertEqual(cursor.execute.call_count, 3)
        self.assertIn('pg_advisory_unlock', cursor.execute.call_args.args[0])

    def test_tick_delivers_each_minute_but_throttles_email_scans(self):
        ticks = iter((1000, 1060))
        runner = CronRunner(email_interval=300, clock=lambda: next(ticks))
        runner._lock.acquire()
        calls = []
        with patch('dashboard.cron.dispatch_due_pushes', side_effect=lambda: calls.append('web_alarm') or 0), \
             patch('dashboard.cron.dispatch_meeting_pushes', side_effect=lambda: calls.append('web_updates') or 0), \
             patch('dashboard.cron.dispatch_due_native_pushes', return_value=0), \
             patch('dashboard.cron.dispatch_meeting_native_pushes', return_value=0), \
             patch('dashboard.cron.worker_tick', side_effect=lambda: calls.append('email') or (0, [])):
            runner._run()
            runner._lock.acquire()
            runner._run()
        self.assertEqual(calls, ['web_alarm', 'web_updates', 'email', 'web_updates', 'web_alarm', 'web_updates'])

    def test_queue_refuses_overlap(self):
        runner = CronRunner()
        release = threading.Event()
        started = threading.Event()
        with patch.object(runner, '_run', side_effect=lambda: (started.set(), release.wait(2), runner._lock.release())):
            self.assertTrue(runner.queue())
            self.assertTrue(started.wait(1))
            self.assertFalse(runner.queue())
            release.set()
