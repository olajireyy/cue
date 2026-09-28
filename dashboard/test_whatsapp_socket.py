import asyncio
import json
from pathlib import Path
import shutil
import time
import uuid
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase, SimpleTestCase, override_settings
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext

from dashboard import whatsapp_linking as linking
from dashboard.credential_crypto import decrypt_bytes
from dashboard.models import WhatsAppSocketSession, Message
from dashboard.whatsapp_runtime import browser_unavailable_reason
from dashboard.whatsapp_session_store import BrowserProfileBackup


@override_settings(CUE_WHATSAPP_TRANSPORT='socket', CUE_WHATSAPP_BROWSER_ENABLED=False,
                   CUE_WHATSAPP_MAX_SESSIONS=2,
                   PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class SocketApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('socket-user', password='test')
        self.other = User.objects.create_user('other-user', password='test')
        self.root = settings.BASE_DIR / ('.socket-test-' + uuid.uuid4().hex)
        self.root.mkdir()
        self.addCleanup(lambda: shutil.rmtree(self.root))
        base = patch.object(linking, 'BASE_DIR', self.root)
        base.start()
        self.addCleanup(base.stop)
        self.path = linking.session_path(self.user.pk)
        self.path.mkdir()
        (self.path / 'socket.token').write_text('test-worker-token')
        self.url = f'/api/internal/whatsapp/socket/{self.user.pk}/'
        self.headers = {'HTTP_AUTHORIZATION': 'Bearer test-worker-token', 'REMOTE_ADDR': '127.0.0.1'}

    def save(self, registered=True):
        state = json.dumps({'creds': {'registered': registered, 'privateKey': 'private-test-key'}, 'keys': {}})
        return self.client.put(self.url, json.dumps({'state': state}), content_type='application/json', **self.headers)

    def test_socket_does_not_require_chromium_on_free_host(self):
        with patch('dashboard.whatsapp_runtime.Path.read_text', return_value=str(512 * 1024 * 1024)):
            self.assertEqual(browser_unavailable_reason(), '')

    def test_authentication_and_tenant_isolation(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.client.get(self.url, **dict(self.headers, REMOTE_ADDR='10.0.0.1')).status_code, 401)
        other_url = f'/api/internal/whatsapp/socket/{self.other.pk}/'
        self.assertEqual(self.client.get(other_url, **self.headers).status_code, 401)
        self.assertEqual(self.client.get(self.url, **self.headers).status_code, 200)

    def test_keys_are_encrypted_and_restored(self):
        self.assertEqual(self.save().status_code, 200)
        saved = WhatsAppSocketSession.objects.get(user=self.user)
        self.assertNotIn('private-test-key', saved.encrypted_state)
        state = self.client.get(self.url, **self.headers).json()['state']
        self.assertEqual(state, decrypt_bytes(saved.encrypted_state).decode())
        self.assertTrue(linking.has_saved_whatsapp_session(self.user.pk))
        self.assertFalse(linking.has_saved_whatsapp_session(self.other.pk))

    def test_unlinked_attempts_are_not_restored_after_restart(self):
        self.assertEqual(self.save(registered=False).status_code, 200)
        self.assertFalse(WhatsAppSocketSession.objects.exists())

    def test_repeated_save_never_downloads_old_session(self):
        self.save()
        original = WhatsAppSocketSession.objects.get(user=self.user)
        with CaptureQueriesContext(connection) as captured:
            self.assertEqual(self.save().status_code, 200)
        session_queries = [query['sql'].upper() for query in captured if 'whatsapp_socket_sessions' in query['sql']]
        self.assertTrue(session_queries)
        self.assertFalse(any(query.lstrip().startswith('SELECT') for query in session_queries))
        saved = WhatsAppSocketSession.objects.get(user=self.user)
        self.assertEqual(saved.pk, original.pk)
        self.assertGreaterEqual(saved.updated_at, original.updated_at)
        self.assertEqual(json.loads(self.client.get(self.url, **self.headers).json()['state'])['creds']['privateKey'], 'private-test-key')

    def test_incoming_messages_use_existing_ingestion_and_deduplication(self):
        payload = {'sender': 'Ada', 'text': 'Team meeting tomorrow at 10am', 'group': 'Team',
                   'id': 'group@g.us:message-one', 'timestamp': time.time()}
        for _ in range(2):
            response = self.client.post(self.url, json.dumps(payload), content_type='application/json', **self.headers)
            self.assertEqual(response.status_code, 200)
        self.assertEqual(Message.objects.filter(user=self.user, source='whatsapp@Team').count(), 1)
        self.assertFalse(Message.objects.filter(user=self.other).exists())

    def test_invalid_payload_is_rejected(self):
        for payload in ({'state': 'not json'}, {'state': '[]'}, {'state': '{}'}):
            self.assertEqual(self.client.put(self.url, json.dumps(payload), content_type='application/json', **self.headers).status_code, 400)

    def test_logout_deletes_only_its_users_session(self):
        self.save()
        WhatsAppSocketSession.objects.create(user=self.other, encrypted_state='other')
        self.assertEqual(self.client.delete(self.url, **self.headers).status_code, 200)
        self.assertFalse(WhatsAppSocketSession.objects.filter(user=self.user).exists())
        self.assertTrue(WhatsAppSocketSession.objects.filter(user=self.other).exists())

    def test_socket_launch_uses_node_and_never_starts_browser(self):
        process = MagicMock(pid=456)
        process.poll.return_value = None
        with patch.object(linking, '_daemon_running', return_value=False), \
             patch.object(linking, 'write_process_record'), \
             patch.object(linking.shutil, 'which', return_value='node'), \
             patch.object(linking.subprocess, 'Popen', return_value=process) as start:
            linking.link_session(self.user.pk, 'qr')
        command = start.call_args.args[0]
        self.assertEqual(command[0], 'node')
        self.assertTrue(any('worker.mjs' in value for value in command))
        self.assertFalse(any('whatsapp_daemon.py' in value for value in command))

    @override_settings(CUE_WHATSAPP_MAX_SESSIONS=1)
    def test_capacity_rejects_additional_workers(self):
        other_path = linking.session_path(self.other.pk)
        other_path.mkdir()
        with patch.object(linking, '_daemon_running', side_effect=lambda path: path == other_path), \
             patch.object(linking.shutil, 'which', return_value='node'), \
             patch.object(linking.subprocess, 'Popen') as start:
            with self.assertRaises(linking.LinkingError) as error:
                linking.link_session(self.user.pk, 'qr')
            self.assertEqual(error.exception.status, 409)
            start.assert_not_called()

    @override_settings(CUE_WHATSAPP_MAX_SESSIONS=0)
    def test_zero_cap_allows_another_user_with_many_active_workers(self):
        occupied = []
        for user_id in range(100, 110):
            path = linking.session_path(user_id)
            path.mkdir()
            occupied.append(path)
        process = MagicMock(pid=456)
        process.poll.return_value = None
        with patch.object(linking, '_daemon_running', side_effect=lambda path: path in occupied), \
             patch.object(linking, 'write_process_record') as record, \
             patch.object(linking.shutil, 'which', return_value='node'), \
             patch.object(linking.subprocess, 'Popen', return_value=process) as start:
            result = linking.link_session(self.user.pk, 'qr')
        self.assertTrue(result['success'])
        start.assert_called_once()
        self.assertEqual(start.call_args.args[0][-2], str(self.user.pk))
        record.assert_called_once_with(self.path / 'daemon.pid', 456)

    def test_restore_finds_database_session_without_local_profile(self):
        self.save()
        with patch('dashboard.management.commands.cue_restore_whatsapp.link_session') as start:
            call_command('cue_restore_whatsapp')
        start.assert_called_once_with(self.user.pk, 'restart')


class BackupSchedulingTests(SimpleTestCase):
    def test_failed_backups_are_throttled_and_run_off_event_loop(self):
        attempts = []
        def backup(*args):
            with self.assertRaises(RuntimeError):
                asyncio.get_running_loop()
            attempts.append(args)
            return False
        scheduler = BrowserProfileBackup(interval=600)
        async def run():
            self.assertFalse(scheduler.run_if_due(1, '/test/profile'))
            self.assertFalse(scheduler.run_if_due(1, '/test/profile'))
        with patch('dashboard.whatsapp_session_store.backup_profile', side_effect=backup), \
             patch('dashboard.whatsapp_session_store.time.monotonic', return_value=100):
            asyncio.run(run())
        self.assertEqual(len(attempts), 1)

    @override_settings(CUE_WHATSAPP_TRANSPORT='browser', CUE_WHATSAPP_BROWSER_ENABLED=True)
    def test_browser_is_rejected_on_512mb_host(self):
        with patch('dashboard.whatsapp_runtime.Path.read_text', return_value=str(512 * 1024 * 1024)):
            self.assertIn('512 MB', browser_unavailable_reason())
