from django.test import SimpleTestCase


class CompanionCsrfTests(SimpleTestCase):
    def test_anonymous_companion_can_bootstrap_csrf(self):
        response = self.client.get('/api/auth/csrf/')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['csrf_token'])
        self.assertTrue(response.cookies['csrftoken'].value)
        self.assertEqual(self.client.post('/api/auth/csrf/').status_code, 405)
