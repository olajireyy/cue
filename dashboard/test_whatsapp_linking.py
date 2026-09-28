import ast
import os
from pathlib import Path
import shutil
import uuid
import time
from unittest.mock import patch, MagicMock

from django.conf import settings
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings
from dashboard import whatsapp_linking as linking


@override_settings(CUE_WHATSAPP_BROWSER_ENABLED=False)
class HostedWhatsAppAvailabilityTests(SimpleTestCase):
    def test_hosted_server_reports_companion_requirement_without_starting_worker(self):
        status = linking.get_whatsapp_status(1)
        self.assertEqual(status['daemon_status'], 'unavailable')
        self.assertIn('disabled', status['status_detail'])
        with self.assertRaises(linking.LinkingError) as error:
            linking.link_session(1, 'qr')
        self.assertEqual(error.exception.status, 503)


class LinkingSessionTests(TestCase):
    def setUp(self):
        # Inherit workspace ACLs; Python's private temp ACL excludes Windows sandbox tokens.
        self.root = settings.BASE_DIR / ('.linking-test-' + uuid.uuid4().hex)
        self.root.mkdir()
        def cleanup():
            assert self.root.resolve().parent == settings.BASE_DIR.resolve()
            shutil.rmtree(self.root)
        self.addCleanup(cleanup)
        self.base = patch.object(linking, 'BASE_DIR', self.root)
        self.base.start()
        self.addCleanup(self.base.stop)
        self.path = linking.session_path(2)
        self.path.mkdir()

    def state(self, mode='qr', status='qr_ready', elapsed=1):
        linking.write_json(self.path / 'operation.json', dict(mode=mode, timestamp=time.time() - elapsed, request_id='request-2'))
        linking.write_json(self.path / 'status.json', dict(status=status, detail='Provider status'))
        (self.path / 'daemon.pid').write_text('123')
        (self.path / 'heartbeat.txt').write_text(str(time.time()))

    def status(self, running=True):
        with patch.object(linking, 'process_running', return_value=running):
            return linking.get_whatsapp_status(2)

    def test_no_user_fallback(self):
        for value in [None, 0, -1, True, '../1']:
            with self.assertRaises(ValueError):
                linking.session_path(value)

    def test_shared_and_other_user_artifacts_never_returned_or_deleted(self):
        for folder in ['whatsapp_session', 'whatsapp_session_1']:
            path = self.root / folder
            path.mkdir()
            (path / 'qr_code.png').write_bytes(b'other-user-qr')
            (path / 'connected.flag').write_text('1')
            (path / 'pair_code.txt').write_text('ABCD-1234')
        self.assertIsNone(self.status(False)['qr_image'])
        self.assertIsNone(self.status(False)['pairing_code'])
        self.assertFalse(self.status(False)['connected'])
        self.assertTrue((self.root / 'whatsapp_session_1/connected.flag').exists())

    def test_idle_phone_screen_does_not_generate(self):
        self.assertEqual(self.status(False)['daemon_status'], 'disconnected')
        self.assertIsNone(self.status(False)['linking_mode'])

    def test_qr_requires_current_live_request(self):
        self.state()
        (self.path / 'qr_code.png').write_bytes(b'provider-qr')
        self.assertTrue(self.status()['has_qr'])
        self.assertIsNone(self.status(False)['qr_image'])
        os.utime(self.path / 'qr_code.png', (time.time() - 100, time.time() - 100))
        self.assertIsNone(self.status()['qr_image'])

    def test_pair_code_is_only_visible_for_pair_request(self):
        self.state()
        (self.path / 'pair_code.txt').write_text('ABCD-1234')
        self.assertIsNone(self.status()['pairing_code'])
        self.state(mode='pair')
        self.assertEqual(self.status()['pairing_code'], 'ABCD-1234')

    def test_expired_code_is_not_reused(self):
        self.state(mode='pair', elapsed=200)
        (self.path / 'pair_code.txt').write_text('ABCD-1234')
        os.utime(self.path / 'pair_code.txt', (time.time() - 80, time.time() - 80))
        self.assertIsNone(self.status()['pairing_code'])
        self.assertEqual(self.status()['daemon_status'], 'pairing_failed')

    def test_phone_linking_progress_replaces_code_even_after_code_expires(self):
        for stage in ('connecting', 'syncing_chats', 'reconnecting'):
            for has_code in (True, False):
                with self.subTest(stage=stage, has_code=has_code):
                    self.state(mode='pair', status=stage, elapsed=200)
                    linking.write_json(self.path / 'status.json', dict(
                        status=stage, detail='Finishing WhatsApp setup…', timestamp=time.time(),
                    ))
                    if has_code:
                        (self.path / 'pair_code.txt').write_text('ABCD-1234')
                    else:
                        (self.path / 'pair_code.txt').unlink(missing_ok=True)
                    result = self.status()
                    self.assertEqual(result['daemon_status'], stage)
                    self.assertIsNone(result['pairing_code'])
                    self.assertEqual(result['linking_mode'], 'pair')

    def test_stalled_connection_progress_reports_error(self):
        self.state(mode='pair', status='connecting', elapsed=400)
        linking.write_json(self.path / 'status.json', dict(
            status='connecting', timestamp=time.time() - 400,
        ))
        self.assertEqual(self.status()['daemon_status'], 'error')

    def test_stalled_qr_generation_reports_error(self):
        self.state(elapsed=200, status='initializing')
        self.assertEqual(self.status()['daemon_status'], 'error')

    def test_dead_process_never_reports_connected(self):
        self.state(status='connected')
        (self.path / 'connected.flag').write_text('1')
        self.assertTrue(self.status()['connected'])
        self.assertFalse(self.status(False)['connected'])
        # Reading status does not erase saved state.
        self.assertTrue((self.path / 'connected.flag').exists())

    def test_reconnecting_session_is_not_expired_by_its_original_link_request(self):
        self.state(status='reconnecting', elapsed=3600)
        linking.write_json(self.path / 'status.json', dict(
            status='reconnecting', detail='Reconnecting to WhatsApp…', timestamp=time.time(),
        ))
        self.assertEqual(self.status()['daemon_status'], 'reconnecting')

    def test_reused_pid_is_not_treated_as_the_daemon(self):
        (self.path / 'daemon.pid').write_text('7152')
        (self.path / 'daemon.started').write_text('100')
        with patch.object(linking, '_process_started_at', return_value=200), \
             patch.object(linking.os, 'kill'):
            self.assertFalse(linking._daemon_running(self.path))

    def test_invalid_phone_never_starts_worker_or_creates_request(self):
        with patch.object(linking.subprocess, 'Popen') as start:
            for phone in ['', None, 'abc', '+0', '08012345678', '+1234567890123456']:
                with self.assertRaises(linking.LinkingError):
                    linking.link_session(2, 'pair', phone)
            start.assert_not_called()
        self.assertFalse((self.path / 'phone_request.txt').exists())

    def test_spawn_failure_returns_error(self):
        with patch.object(linking, 'process_running', return_value=False), \
             patch.object(linking.subprocess, 'Popen', side_effect=OSError('unavailable')):
            with self.assertRaises(linking.LinkingError):
                linking.link_session(2, 'qr')
        self.assertEqual(self.status(False)['daemon_status'], 'error')

    def test_phone_request_is_written_only_for_its_user(self):
        process = MagicMock(pid=456)
        process.poll.return_value = None
        pairing = {
            'country_iso': 'NG', 'country_name': 'Nigeria',
            'country_calling_code': '234', 'national_number': '8012345678',
        }
        with patch.object(linking, 'process_running', return_value=False), \
             patch.object(linking.subprocess, 'Popen', return_value=process):
            result = linking.link_session(2, 'pair', '+234 801 234 5678', pairing)
        self.assertEqual(result['status'], 'starting')
        request = linking.read_json(self.path / 'phone_request.txt')
        self.assertEqual(request['phone'], '+2348012345678')
        self.assertEqual(request['country_iso'], 'NG')
        self.assertEqual(request['national_number'], '8012345678')
        self.assertFalse((self.root / 'whatsapp_session').exists())
        self.assertFalse((self.root / 'whatsapp_session_1').exists())

    def test_pair_request_reuses_running_worker(self):
        (self.path / 'daemon.pid').write_text('123')
        pairing = {
            'country_iso': 'NG', 'country_name': 'Nigeria',
            'country_calling_code': '234', 'national_number': '8012345678',
        }
        with patch.object(linking, '_daemon_running', return_value=True), \
             patch.object(linking, '_stop') as stop, \
             patch.object(linking.subprocess, 'Popen') as start:
            result = linking.link_session(2, 'pair', '+2348012345678', pairing)
        self.assertEqual(result['status'], 'starting')
        self.assertEqual(linking.read_json(self.path / 'operation.json')['mode'], 'pair')
        self.assertEqual(linking.read_json(self.path / 'phone_request.txt')['phone'], '+2348012345678')
        stop.assert_not_called()
        start.assert_not_called()

    def test_restart_preserves_saved_login_and_reports_restoring(self):
        profile = self.path / 'user_data/Default'
        profile.mkdir(parents=True)
        (profile / 'session').write_text('test')
        (self.path / 'connected.flag').write_text('connected')
        process = MagicMock(pid=456)
        process.poll.return_value = None
        with patch.object(linking, 'process_running', return_value=False), \
             patch.object(linking.subprocess, 'Popen', return_value=process):
            result = linking.link_session(2, 'restart')
        self.assertEqual(result['status'], 'starting')
        self.assertTrue(profile.exists())
        self.assertTrue((self.path / 'connected.flag').exists())
        self.assertEqual(linking.read_json(self.path / 'status.json')['detail'], 'Restoring saved WhatsApp session…')

    def test_remote_logout_waits_for_worker_confirmation(self):
        def confirm_logout(_seconds):
            (self.path / 'logout_complete.flag').write_text('done')

        with patch.object(linking, 'process_running', return_value=True), \
             patch.object(linking.time, 'sleep', side_effect=confirm_logout):
            self.assertTrue(linking._request_remote_logout(self.path))
        self.assertTrue((self.path / 'logout.flag').exists())

    def test_disconnect_only_clears_target_profile(self):
        profile = self.path / 'user_data/Default'
        profile.mkdir(parents=True)
        (profile / 'session').write_text('test')
        other = self.root / 'whatsapp_session_1/user_data/Default'
        other.mkdir(parents=True)
        with patch.object(linking, 'process_running', return_value=False):
            result = linking.link_session(2, 'disconnect')
        self.assertEqual(result['status'], 'disconnected')
        self.assertFalse(profile.exists())
        self.assertTrue(other.exists())

    def test_stop_timeout_never_kills_or_deletes_profile(self):
        profile = self.path / 'user_data'
        profile.mkdir()
        with patch.object(linking, 'process_running', return_value=True), \
             patch.object(linking, '_request_remote_logout', return_value=False), \
             patch.object(linking.time, 'monotonic', side_effect=[0, 7]):
            with self.assertRaises(linking.LinkingError):
                linking.link_session(2, 'disconnect')
        self.assertTrue(profile.exists())

    def test_daemon_remains_valid_python(self):
        code = (settings.BASE_DIR / 'cue/watchers/whatsapp_daemon.py').read_text(encoding='utf-8')
        ast.parse(code)
        self.assertNotIn('spans.slice(0, 8)', code)
        self.assertNotIn('os.path.join(BASE_DIR, "whatsapp_session")', code)
        self.assertNotIn('link_btn.first.click(force=True)', code)
        self.assertIn('click_first_with_dom(link_btn)', code)
        self.assertIn('logout_whatsapp_web(page)', code)
        self.assertIn("spans.length >= 2 && !/\\d/.test(spans[0])", code)
        self.assertIn("len(spans) >= 2 and not re.search(r'\\d', spans[0])", code)
        self.assertIn("groupMatch && !/\\d/.test(groupMatch[1])", code)
        self.assertIn("m_auth and not re.search(r'\\d', m_auth.group(1))", code)
        self.assertIn("combined = re.sub(r'(?<=\\d):\\s+(?=\\d)', ':', combined)", code)
        self.assertNotIn('Chrome/122.0.0.0', code)
        self.assertIn('import subprocess', code)
        self.assertIn('chromium_user_agent(chromium_path)', code)
        self.assertIn('canvas[aria-label*="QR code" i]', code)
        self.assertIn("qrcode.make(payload)", code)
        self.assertNotIn('"--js-flags=--max-old-space-size=160"', code)
        self.assertIn('"--renderer-process-limit=1"', code)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class LinkingApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('link-user', password='test')

    def test_authentication_and_post_required(self):
        for action in ['connect', 'restart', 'pair-code', 'disconnect']:
            url = f'/api/whatsapp/{action}/'
            self.assertEqual(self.client.post(url).status_code, 401)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get('/api/whatsapp/connect/').status_code, 405)

    def test_pair_routes_real_number_and_user_to_manager(self):
        self.client.force_login(self.user)
        payload = {
            'phone_number': '+2348012345678', 'country_iso': 'NG',
            'country_name': 'Nigeria', 'country_calling_code': '234',
            'national_number': '8012345678',
        }
        with patch('dashboard.whatsapp_linking.link_session', return_value={'success': True, 'status': 'starting', 'request_id': 'new'}) as start:
            response = self.client.post('/api/whatsapp/pair-code/', payload, content_type='application/json')
        self.assertEqual(response.status_code, 202)
        start.assert_called_once_with(self.user.pk, 'pair', '+2348012345678', {
            'country_iso': 'NG', 'country_name': 'Nigeria',
            'country_calling_code': '234', 'national_number': '8012345678',
        })

    def test_failure_is_not_http_success(self):
        self.client.force_login(self.user)
        with patch('dashboard.whatsapp_linking.link_session', side_effect=linking.LinkingError('Could not start')):
            response = self.client.post('/api/whatsapp/connect/')
        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.json()['success'])

    def test_status_is_not_cached_and_scoped(self):
        self.client.force_login(self.user)
        with patch('dashboard.whatsapp_linking.get_whatsapp_status', return_value={'connected': False}) as status:
            result = self.client.get('/api/whatsapp/status/')
        status.assert_called_once_with(self.user.pk)
        self.assertEqual(result['Cache-Control'], 'no-store')
