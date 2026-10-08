from unittest.mock import patch

from django.test import SimpleTestCase


class DownloadLinksTests(SimpleTestCase):
    def test_verified_public_builds_are_default_links(self):
        with patch.dict('os.environ', {}, clear=True):
            response = self.client.get('/api/downloads/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'android': 'https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/9f2ad85d87e8a03c9de49e4b9b5ecdaf4cf1a277/Cue-Android.apk',
            'windows': 'https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/9f2ad85d87e8a03c9de49e4b9b5ecdaf4cf1a277/CueSetup.exe',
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

    def test_non_https_downloads_are_not_published(self):
        with patch.dict('os.environ', {
            'CUE_ANDROID_DOWNLOAD_URL': 'http://files.example.test/Cue.apk',
            'CUE_WINDOWS_DOWNLOAD_URL': 'https://user:password@files.example.test/CueSetup.exe',
        }):
            response = self.client.get('/api/downloads/')
        self.assertEqual(response.json(), {'android': '', 'windows': ''})
