import gzip
import os
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from wsgiref.headers import Headers

from django.http import JsonResponse
from django.middleware.gzip import GZipMiddleware
from django.test import RequestFactory, SimpleTestCase, override_settings
from whitenoise import WhiteNoise
from whitenoise.compress import Compressor
from whitenoise.middleware import WhiteNoiseMiddleware

from cue_web.static_headers import frontend_headers
from cue_web.urls import spa_view


class BandwidthTests(SimpleTestCase):
    def test_production_settings_boot_whitenoise_with_real_header_callback(self):
        with patch.dict(os.environ, {
            'CUE_DEBUG': '0', 'CUE_SERVE_FRONTEND': '1',
            'CUE_SECRET_KEY': 'test-only', 'CUE_CREDENTIAL_KEY': 'test-only',
        }):
            config = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'cue_web' / 'settings.py'))
        with TemporaryDirectory() as directory:
            root = Path(directory)
            assets = root / 'assets'
            assets.mkdir()
            (assets / 'index-AbCd1234.js').write_text('console.log("Cue");')
            (root / 'sw.js').write_text('// service worker')
            config.update(STATIC_ROOT=None, WHITENOISE_ROOT=root, FORCE_SCRIPT_NAME=None)
            # Production eagerly indexes files during worker startup. Use the
            # actual settings value, rather than injecting the callback here.
            middleware = WhiteNoiseMiddleware(settings=SimpleNamespace(**config))
            response = middleware(RequestFactory().get('/assets/index-AbCd1234.js'))
            self.assertEqual(response.status_code, 200)
            self.assertIn('immutable', response['Cache-Control'])
            response.close()
            response = middleware(RequestFactory().get('/sw.js'))
            self.assertEqual(response['Cache-Control'], 'no-cache')
            response.close()

    @override_settings(SECURE_SSL_REDIRECT=True, SECURE_REDIRECT_EXEMPT=[r'^api/live/$'])
    def test_hosting_probe_needs_no_database_or_https_redirect(self):
        # SimpleTestCase rejects database queries, including middleware queries.
        response = self.client.get('/api/live/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok', 'service': 'cue'})

    def test_json_compression_preserves_payload_and_supports_plain_clients(self):
        payload = {'messages': ['A repeated meeting description.' * 100] * 10}
        middleware = GZipMiddleware(lambda request: JsonResponse(payload))
        factory = RequestFactory()
        plain = middleware(factory.get('/api/inbox/'))
        compressed = middleware(factory.get('/api/inbox/', HTTP_ACCEPT_ENCODING='gzip'))
        self.assertEqual(compressed['Content-Encoding'], 'gzip')
        self.assertEqual(gzip.decompress(compressed.content), plain.content)
        self.assertLess(len(compressed.content), len(plain.content) // 2)
        self.assertIn('Accept-Encoding', compressed['Vary'])

    def test_vite_assets_use_compressed_files_and_immutable_cache(self):
        with TemporaryDirectory() as directory:
            asset = Path(directory) / 'assets' / 'index-AbCd_123.js'
            asset.parent.mkdir()
            asset.write_text('const value = "compressible content";\n' * 1000)
            Compressor(use_brotli=False).compress(str(asset))
            app = WhiteNoise(lambda env, start: [], root=directory,
                             add_headers_function=frontend_headers)
            response = app.files['/assets/index-AbCd_123.js'].get_response(
                'GET', {'HTTP_ACCEPT_ENCODING': 'gzip'})
            headers = dict(response.headers)
            self.assertEqual(headers['Content-Encoding'], 'gzip')
            self.assertIn('immutable', headers['Cache-Control'])
            self.assertLess(int(headers['Content-Length']), asset.stat().st_size // 2)
            response.file.close()

    def test_entrypoints_revalidate_and_unversioned_assets_are_not_immutable(self):
        for url in ('/index.html', '/sw.js', '/manifest.webmanifest', '/assets/logo.svg'):
            headers = Headers([])
            frontend_headers(headers, '', url)
            if url == '/assets/logo.svg':
                self.assertIsNone(headers.get('Cache-Control'))
            else:
                self.assertEqual(headers['Cache-Control'], 'no-cache')
        with TemporaryDirectory() as directory:
            root = Path(directory)
            index = root / 'frontend' / 'dist' / 'index.html'
            index.parent.mkdir(parents=True)
            index.write_text('<html>Cue</html>')
            with override_settings(BASE_DIR=root):
                response = spa_view(RequestFactory().get('/inbox'))
                self.assertEqual(response['Cache-Control'], 'no-cache')
                response.close()
