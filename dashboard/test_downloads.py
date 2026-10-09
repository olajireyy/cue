from unittest.mock import patch

from django.test import SimpleTestCase


class DownloadLinksTests(SimpleTestCase):
    def test_verified_public_builds_are_default_links(self):
        with patch.dict('os.environ', {}, clear=True):
            response = self.client.get('/api/downloads/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'android': 'https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/ca0761889906c35ecec69f1008a1e6aa50e658d4/Cue-Android-f771a3a-v19.apk?inline=false',
            'windows': 'https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/ca0761889906c35ecec69f1008a1e6aa50e658d4/CueSetup-ecb80c3-v0.2.5.exe?inline=false',
            'android_version_code': 19,
            'windows_version': '0.2.5',
            'android_min_supported_version_code': 0,
            'windows_min_supported_version': '',
        })

    def test_public_links_are_available_without_sign_in(self):
        with patch.dict('os.environ', {
            'CUE_ANDROID_DOWNLOAD_URL': 'https://files.example.test/Cue.apk',
            'CUE_WINDOWS_DOWNLOAD_URL': 'https://files.example.test/CueSetup.exe',
        }):
            response = self.client.get('/api/downloads/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['android'], 'https://files.example.test/Cue.apk')
        self.assertEqual(response.json()['windows'], 'https://files.example.test/CueSetup.exe')
        self.assertEqual(response.json()['android_version_code'], 0)
        self.assertEqual(response.json()['windows_version'], '')
        self.assertEqual(response.json()['android_min_supported_version_code'], 0)
        self.assertEqual(response.json()['windows_min_supported_version'], '')

    def test_non_https_downloads_are_not_published(self):
        with patch.dict('os.environ', {
            'CUE_ANDROID_DOWNLOAD_URL': 'http://files.example.test/Cue.apk',
            'CUE_WINDOWS_DOWNLOAD_URL': 'https://user:password@files.example.test/CueSetup.exe',
        }):
            response = self.client.get('/api/downloads/')
        self.assertEqual(response.json(), {'android': '', 'windows': '', 'android_version_code': 0,
                                           'windows_version': '', 'android_min_supported_version_code': 0,
                                           'windows_min_supported_version': ''})

    def test_replacement_files_need_explicit_matching_versions(self):
        with patch.dict('os.environ', {
            'CUE_ANDROID_DOWNLOAD_URL': 'https://files.example.test/new.apk',
            'CUE_WINDOWS_DOWNLOAD_URL': 'https://files.example.test/new.exe',
            'CUE_ANDROID_VERSION_CODE': '14',
            'CUE_WINDOWS_VERSION': '0.2.0',
        }):
            response = self.client.get('/api/downloads/')
        self.assertEqual(response.json()['android_version_code'], 14)
        self.assertEqual(response.json()['windows_version'], '0.2.0')

    def test_minimum_versions_are_opt_in_and_bounded_by_downloadable_versions(self):
        with patch.dict('os.environ', {
            'CUE_ANDROID_MIN_SUPPORTED_VERSION_CODE': '14',
            'CUE_WINDOWS_MIN_SUPPORTED_VERSION': '0.1.0',
        }, clear=True):
            response = self.client.get('/api/downloads/')
        self.assertEqual(response.json()['android_min_supported_version_code'], 14)
        self.assertEqual(response.json()['windows_min_supported_version'], '0.1.0')

        with patch.dict('os.environ', {
            'CUE_ANDROID_MIN_SUPPORTED_VERSION_CODE': '20',
            'CUE_WINDOWS_MIN_SUPPORTED_VERSION': '0.3.0',
        }, clear=True):
            response = self.client.get('/api/downloads/')
        self.assertEqual(response.json()['android_min_supported_version_code'], 0)
        self.assertEqual(response.json()['windows_min_supported_version'], '')
