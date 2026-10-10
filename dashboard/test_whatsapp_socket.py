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
from dashboard.models import WhatsAppSocketSession, WhatsAppSocketRecord, Message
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

    def test_changed_credential_key_can_be_recovered_by_forgetting_session(self):
        with override_settings(CUE_CREDENTIAL_KEY='original-key'):
            self.save()
            self.patch_state({'keys': {'session': {'key': 'saved-value'}}})
        WhatsAppSocketSession.objects.create(user=self.other, encrypted_state='other-user-state')
        with override_settings(CUE_CREDENTIAL_KEY='new-key'):
            response = self.client.get(self.url, **self.headers)
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()['code'], 'session_unreadable')
            self.assertTrue(linking.has_saved_whatsapp_session(self.user.pk))
            with patch.object(linking, '_request_remote_logout', return_value=False), \
                 patch.object(linking, '_stop'):
                result = linking.link_session(self.user.pk, 'disconnect')
            self.assertTrue(result['success'])
            self.assertFalse(linking.has_saved_whatsapp_session(self.user.pk))
            self.assertFalse(WhatsAppSocketRecord.objects.exists())
            self.assertTrue(WhatsAppSocketSession.objects.filter(user=self.other).exists())
            # A new worker gets a new token and starts without saved keys.
            (self.path / 'socket.token').write_text('test-worker-token')
            self.assertIsNone(self.client.get(self.url, **self.headers).json()['state'])
            self.assertEqual(self.save().status_code, 200)
            self.assertIsNotNone(self.client.get(self.url, **self.headers).json()['state'])

    def patch_state(self, data):
        return self.client.patch(self.url, json.dumps(data), content_type='application/json', **self.headers)

    def test_delta_restores_legacy_keys_changes_deletions_and_credentials(self):
        baseline = {'creds': {'registered': True}, 'keys': {'session': {'keep': 'original', 'delete': 'old'}}}
        self.client.put(self.url, json.dumps({'state': json.dumps(baseline)}), content_type='application/json', **self.headers)
        self.assertEqual(self.patch_state({'creds': {'registered': True, 'counter': 2},
            'keys': {'session': {'delete': None, 'new': {'type': 'Buffer', 'data': 'AQI='}}}}).status_code, 200)
        restored = json.loads(self.client.get(self.url, **self.headers).json()['state'])
        self.assertEqual(restored['creds']['counter'], 2)
        self.assertEqual(restored['keys']['session'], {'keep': 'original', 'new': {'type': 'Buffer', 'data': 'AQI='}})
        self.assertEqual(WhatsAppSocketRecord.objects.count(), 3)
        self.assertEqual(self.patch_state({'keys': {'session': {'new': 'replaced'}}}).status_code, 200)
        self.assertEqual(WhatsAppSocketRecord.objects.count(), 3)  # Bounded latest values, not an append-only log.
        self.assertEqual(json.loads(self.client.get(self.url, **self.headers).json()['state'])['keys']['session']['new'], 'replaced')
        self.assertNotIn('replaced', WhatsAppSocketRecord.objects.first().encrypted_record)

    def test_delta_does_not_transfer_baseline_and_snapshot_resets_overlay(self):
        self.save()
        original = WhatsAppSocketSession.objects.get(user=self.user).encrypted_state
        with CaptureQueriesContext(connection) as captured:
            self.assertEqual(self.patch_state({'keys': {'session': {'key': 'small'}}}).status_code, 200)
        self.assertFalse(any('encrypted_state' in query['sql'].lower() for query in captured))
        self.assertEqual(WhatsAppSocketSession.objects.get(user=self.user).encrypted_state, original)
        self.save()
        self.assertFalse(WhatsAppSocketRecord.objects.exists())
        self.assertEqual(json.loads(self.client.get(self.url, **self.headers).json()['state'])['keys'], {})

    def test_invalid_delta_is_atomic_and_requires_an_existing_session(self):
        self.assertEqual(self.patch_state({'keys': {}}).status_code, 409)
        self.save()
        for changes in ({'creds': None}, {'creds': {'registered': False}}, {'keys': []},
                        {'keys': {'valid': {'key': 'value'}, 'invalid': []}}):
            self.assertEqual(self.patch_state(changes).status_code, 400)
        self.assertFalse(WhatsAppSocketRecord.objects.exists())

    def test_logout_cascades_delta_records(self):
        self.save()
        self.patch_state({'keys': {'session': {'key': 'value'}}})
        self.assertTrue(WhatsAppSocketRecord.objects.exists())
        self.client.delete(self.url, **self.headers)
        self.assertFalse(WhatsAppSocketRecord.objects.exists())

    def test_failed_delta_transaction_keeps_previous_durable_state(self):
        from django.db import OperationalError
        from dashboard.whatsapp_socket_store import save_changes
        self.save()
        save_changes(self.user.pk, {'keys': {'session': {'key': 'before'}}})
        with patch('dashboard.whatsapp_socket_store.WhatsAppSocketSession.objects.filter') as session_filter:
            session_filter.return_value.update.side_effect = OperationalError('database offline')
            with self.assertRaises(OperationalError):
                save_changes(self.user.pk, {'keys': {'session': {'key': 'after'}}})
        restored = json.loads(self.client.get(self.url, **self.headers).json()['state'])
        self.assertEqual(restored['keys']['session']['key'], 'before')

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

    def test_back_to_back_distinct_provider_messages_are_all_ingested(self):
        for index in range(5):
            payload={'sender':'Ada','text':f'Meeting tomorrow at {index+10} oclock about project {index}', 'group':'Team','id':f'group@g.us:burst-{index}','timestamp':time.time()}
            response=self.client.post(self.url,json.dumps(payload),content_type='application/json',**self.headers)
            self.assertEqual(response.status_code,200)
        self.assertEqual(Message.objects.filter(user=self.user,source='whatsapp@Team').count(),5)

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

    def test_queue_is_encrypted_and_restored_across_restarts(self):
        self.save()
        item = {'id': 'group@g.us:msg-1', 'text': 'Project sync tomorrow at 3pm', 'sender': 'Ada',
                'group': 'Project Team', 'timestamp': 1728550000}
        response = self.client.put(self.url, json.dumps({'queue': [item]}), content_type='application/json', **self.headers)
        self.assertEqual(response.status_code, 200)
        saved = WhatsAppSocketSession.objects.get(user=self.user)
        self.assertTrue(saved.encrypted_queue)
        self.assertNotIn('Project sync', saved.encrypted_queue)
        self.assertIn('cue:v1:', saved.encrypted_queue)
        get_res = self.client.get(self.url, **self.headers).json()
        self.assertEqual(len(get_res.get('queue', [])), 1)
        self.assertEqual(get_res['queue'][0]['id'], 'group@g.us:msg-1')
        self.assertEqual(get_res['queue'][0]['text'], 'Project sync tomorrow at 3pm')

    def test_empty_queue_clears_encrypted_queue_without_redundant_writes(self):
        self.save()
        item = {'id': 'msg-1', 'text': 'hello'}
        self.assertEqual(self.client.put(self.url, json.dumps({'queue': [item]}), content_type='application/json', **self.headers).status_code, 200)
        saved = WhatsAppSocketSession.objects.get(user=self.user)
        self.assertTrue(saved.encrypted_queue)
        # Empty queue clears the encrypted column
        self.assertEqual(self.client.put(self.url, json.dumps({'queue': []}), content_type='application/json', **self.headers).status_code, 200)
        saved.refresh_from_db()
        self.assertEqual(saved.encrypted_queue, '')
        self.assertEqual(self.client.get(self.url, **self.headers).json()['queue'], [])
        # Repeated empty queue writes emit no UPDATE
        with CaptureQueriesContext(connection) as captured:
            self.assertEqual(self.client.put(self.url, json.dumps({'queue': []}), content_type='application/json', **self.headers).status_code, 200)
        self.assertFalse(any(query['sql'].strip().upper().startswith('UPDATE') for query in captured))

    def test_queue_requires_existing_session_and_valid_payload(self):
        # 409 when session doesn't exist
        self.assertEqual(self.client.put(self.url, json.dumps({'queue': []}), content_type='application/json', **self.headers).status_code, 409)
        self.save()
        # Invalid payloads return 400
        for invalid in ({'queue': 'not a list'}, {'queue': [123]}, {'queue': [{'id': 'only-id'}]}, {'queue': [{'text': 'no-id'}]}):
            self.assertEqual(self.client.put(self.url, json.dumps(invalid), content_type='application/json', **self.headers).status_code, 400)

    def test_write_metrics_records_queue_traffic(self):
        from dashboard.whatsapp_socket_store import metrics
        before_writes = metrics.totals['queue_writes']
        before_bytes = metrics.totals['encrypted_payload_bytes']
        self.save()
        item = {'id': 'msg-10', 'text': 'Call at 4pm', 'sender': 'Bob'}
        self.client.put(self.url, json.dumps({'queue': [item]}), content_type='application/json', **self.headers)
        self.assertEqual(metrics.totals['queue_writes'], before_writes + 1)
        self.assertGreater(metrics.totals['encrypted_payload_bytes'], before_bytes)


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
