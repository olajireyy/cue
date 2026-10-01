import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
from wsgiref.headers import Headers

from django.http import JsonResponse
from django.middleware.gzip import GZipMiddleware
from django.test import RequestFactory, SimpleTestCase, override_settings
from whitenoise import WhiteNoise
from whitenoise.compress import Compressor

from cue_web.static_headers import frontend_headers
from cue_web.urls import spa_view


class BandwidthTests(SimpleTestCase):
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
